#ifndef WV_ART
#define WV_ART 1  // album art arrays in the View (hud_wide.py sets 0 while ALBUM_ART is off)
#endif
// CarPlay HUD Wide View: the whole guidance as ONE 248 x 116 picture in the cluster's junction view (handle 0x13, frame 3).
// Included into hud.h (namespace hud) by patch/hud_wide.py, before showRound. Freestanding: no libc beyond what hud.h uses,
// no floating point, no division by a variable (udiv), no static constructors.
//
// Only the junction view's own box is drawn (x = 0, 248 x 116): never the "full HUD" offset (x = -158).
// The picture data is C05 (format 0x83, 16-bit run length) as st1ng/nbtevo-carplay-advanced 2.0.0-beta.9's c05code.h
// (PolyForm Noncommercial 1.0.0) codes it, and the calls are that release's: 220 (clear 0x13), C05 in 438-byte segments,
// then 204 0x01 off, 0x10 on, 0x13 on, 20E 0x14 -> 0x13 (the junction view shown); at the end 0x13 off, 0x10 off, 0x01 on.
// Layout rules: renderer/hudrender.py and docs/RULES.md of the Wide View repository (the PC reference of this file).
#include "wideview_assets.h"
#include "wvcars.h"  // 0.2.0-beta.19: the colour cars (device/gen_cars.py)
#include "wvscene.h"  // 1.1.26: tunnel / underpass / overpass / toll gate pictures (device/gen_scenes.py)
#include "wvsnow.h"  // 12/19: the winter theme's town and snowman (device/gen_winter.py, the user's illustration)
#include "wvuk.h"    // 12/19: the British theme's background (device/gen_uk.py, the user's Westminster illustration)
#include "wvseason.h" // 12/20: 계절 테마 6개 바탕(device/gen_seasons.py, 사용자 일러스트)

namespace wv {

enum { W = 248, H = 116, kSeg = 438, kHandle = 0x13, kHandle2 = 0x14 };  // the junction view's pair (the blink's other phase in 0x14)

u16 g_px[W * H];
#ifndef WV_CORE_ONLY  // the C05 coding is the 1.6 glue's (2.0: the clusterhud service codes the picture)
u8 g_c05[32768];  // a picture is 3-20 KB (0.1.0-beta.8: halved, the library's memory)
#endif

inline u16 rgb(u32 r, u32 g, u32 b) { return (u16)(0x8000u | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)); }
const u16 kBlack = 0x8000;
inline u16 cWhite() { return rgb(250, 250, 250); }
inline u16 cGreen() { return rgb(110, 235, 40); }
inline u16 cRed() { return rgb(235, 35, 35); }
inline u16 cDark() { return rgb(15, 15, 15); }
inline u16 cBarBg() { return rgb(70, 70, 70); }

inline u16 mix(u16 d, u16 c, u32 a) {
  if (a >= 3)
    return c;
  if (!a)
    return d;
  u32 dr = (d >> 10) & 31, dg = (d >> 5) & 31, db = d & 31, cr = (c >> 10) & 31, cg = (c >> 5) & 31, cb = c & 31;
  u32 r = (dr * (3 - a) + cr * a + 1) / 3, g = (dg * (3 - a) + cg * a + 1) / 3, b = (db * (3 - a) + cb * a + 1) / 3;
  return (u16)(0x8000u | (r << 10) | (g << 5) | b);
}

// 1.0.31 (the user 12/25, "글로우만 저렇게"): the main arrow's glow, coloured by the distance left (menu '화살표 글로우', file
// hud_glow_off: present = off; ticked by default). The HUD adds light, so the halo is dimmer pixels of one colour around the arrow:
// a bright outline (2 px), then a soft fall over 4 more. Not the next turn's small arrow.
bool g_glow = true;
u16 glowByDist(const char *num, const char *unit) {  // blue far, then yellow-green, amber, orange, red near
  if (!num[0])
    return rgb(70, 175, 255);  // 1.0.33: no distance yet: far (it read 0 m, red)
  u32 m = 0;
  for (const char *p = num; *p && *p != '.'; p++)
    if (*p >= '0' && *p <= '9')
      m = m * 10 + (u32)(*p - '0');
  if (unit && unit[0] == 'k')
    m = m * 1000 + 999;  // km: far
  return m > 90 ? rgb(70, 175, 255) : m > 70 ? rgb(190, 235, 110) : m > 50 ? rgb(255, 185, 40) : m > 35 ? rgb(255, 120, 50) : rgb(255, 45, 45);
}
// around the pixels of colour src in the box: every other pixel within 6 px gets the halo colour, fainter with the distance (the
// brighter of it and what is there, per channel: the arrow's soft edge blends in, the grey road and ring stay)
// 1.0.33: the halo map is kept while the box, src and the box's pixels are the same (the arrow changes at a turn, not every frame):
// a sum of the box's pixels finds a change; about 170 neighbour reads a pixel otherwise, every picture
void glow(int x0, int y0, int x1, int y1, u16 src, u16 halo) {
  static const u8 fall[7] = { 0, 255, 235, 150, 85, 45, 20 };  // /256 at distance 1..6
  static u8 near[W * H];
  const int r = 6;
  if (x0 < 0) x0 = 0;
  if (y0 < 0) y0 = 0;
  if (x1 > W) x1 = W;
  if (y1 > H) y1 = H;
  const u32 hr = (halo >> 10) & 31, hg = (halo >> 5) & 31, hb = halo & 31;
  static int kx0 = -1, ky0, kx1, ky1;
  static u16 ksrc;
  static u32 ksum;
  u32 sum = 0;
  for (int y = y0; y < y1; y++)
    for (int x = x0; x < x1; x++)
      sum = sum * 31u + g_px[y * W + x];
  const bool same = kx0 == x0 && ky0 == y0 && kx1 == x1 && ky1 == y1 && ksrc == src && ksum == sum;
  kx0 = x0, ky0 = y0, kx1 = x1, ky1 = y1, ksrc = src, ksum = sum;
  for (int y = y0; y < y1 && !same; y++)
    for (int x = x0; x < x1; x++) {
      u8 best = 0;
      if (g_px[y * W + x] != src)
        for (int dy = -r; dy <= r; dy++)
          for (int dx = -r; dx <= r; dx++) {
            int qx = x + dx, qy = y + dy, d2 = dx * dx + dy * dy;
            if (qx < 0 || qy < 0 || qx >= W || qy >= H || d2 > r * r || g_px[qy * W + qx] != src)
              continue;
            int d = d2 <= 1 ? 1 : d2 <= 4 ? 2 : d2 <= 9 ? 3 : d2 <= 16 ? 4 : d2 <= 25 ? 5 : 6;
            if (fall[d] > best)
              best = fall[d];
          }
      near[y * W + x] = best;
    }
  for (int y = y0; y < y1; y++)
    for (int x = x0; x < x1; x++)
      if (u8 f = near[y * W + x]) {
        u16 o = g_px[y * W + x];
        u32 r0 = (o >> 10) & 31, g0 = (o >> 5) & 31, b0 = o & 31, r1 = (hr * f) >> 8, g1 = (hg * f) >> 8, b1 = (hb * f) >> 8;
        g_px[y * W + x] = (u16)(0x8000u | ((r0 > r1 ? r0 : r1) << 10) | ((g0 > g1 ? g0 : g1) << 5) | (b0 > b1 ? b0 : b1));
      }
}

void clear() {
  for (u32 i = 0; i < (u32)(W * H); i++)
    g_px[i] = kBlack;
}
void rect(int x0, int y0, int x1, int y1, u16 c) {  // inclusive
  if (x0 < 0) x0 = 0;
  if (y0 < 0) y0 = 0;
  if (x1 >= W) x1 = W - 1;
  if (y1 >= H) y1 = H - 1;
  for (int y = y0; y <= y1; y++)
    for (int x = x0; x <= x1; x++)
      g_px[y * W + x] = c;
}
// a 2-bit mask (rows packed 4 pixels a byte, high bits first) at x, y in colour c
// a name that scrolls is drawn only inside its box (0.2.0-beta.14): blitBits leaves x outside [g_clipL, g_clipR) alone
int g_clipL = 0, g_clipR = W;
void blitBits(const u8 *bits, int w, int h, int x, int y, u16 c) {
  int rowBytes = (w + 3) >> 2;
  for (int j = 0; j < h; j++) {
    int py = y + j;
    if (py < 0 || py >= H)
      continue;
    const u8 *row = bits + j * rowBytes;
    for (int i = 0; i < w; i++) {
      int px = x + i;
      if (px < g_clipL || px >= g_clipR)
        continue;
      u32 a = (row[i >> 2] >> (6 - 2 * (i & 3))) & 3;
      if (a)
        g_px[py * W + px] = mix(g_px[py * W + px], c, a);
    }
  }
}
void mask(int id, int x, int y, u16 c) {
  if (id < 0 || id >= kWvMaskN)
    return;
  const WvMask &m = kWvMasks[id];
  blitBits(kWvData + m.off, m.w, m.h, x + m.bx, y + m.by, c);
}
int maskW(int id) { return id >= 0 && id < kWvMaskN ? kWvMasks[id].w : 0; }
// the no-route car (v.car 1..5 f56 f55 f57 f54 f60): the line art (a mask), or beta.19's picture in a paint (1..)
int carMask(int car) {
  static const int cars[5] = { kWv_CAR_F56, kWv_CAR_F55, kWv_CAR_F57, kWv_CAR_F54, kWv_CAR_F60 };
  return car >= 1 && car <= 5 ? cars[car - 1] : -1;
}
bool carPainted(int car, int paint) { return car >= 1 && car <= 5 && paint >= 1 && paint <= kWvCarPics[car - 1].n; }
int carW(int car, int paint) { return carPainted(car, paint) ? kWvCarPics[car - 1].w : maskW(carMask(car)); }
// beta.19: a colour car (wvcars.h): paint pixels in the paint's colour times their shade, the rest a grey level; clipped at the edges
void carPic(const WvCarPic &c, int k, int x, int y) {
  const u8 *pc = c.rgb + 3 * k;
  for (int j = 0; j < c.h; j++) {
    int py = y + j;
    if (py < 0 || py >= H)
      continue;
    for (int i = 0; i < c.w; i++) {
      int px = x + i;
      u32 v = c.px[j * c.w + i];
      if (px < 0 || px >= W || !v)
        continue;
      if (v >= 128) {
        u32 sh = v - 128;  // 0..127
        g_px[py * W + px] = rgb((pc[0] * sh) >> 7, (pc[1] * sh) >> 7, (pc[2] * sh) >> 7);
      } else
        g_px[py * W + px] = rgb(v * 2, v * 2, v * 2);
    }
  }
}

// 1.1.26: a junction picture (wvscene.h): its colour pixels, then its arrow (a 2-bit mask) in c; clipped at the edges
void scene(const WvScene &sc, int x, int y, u16 c) {
  for (int j = 0; j < sc.h; j++) {
    int py = y + j;
    if (py < 0 || py >= H)
      continue;
    for (int i = 0; i < sc.w; i++) {
      int px = x + i;
      u16 v = sc.px[j * sc.w + i];
      if (v && px >= 0 && px < W)
        g_px[py * W + px] = v;
    }
  }
  blitBits(sc.arrow, sc.w, sc.h, x, y, c);
}

// ---- text
const WvFont *font(bool num, u32 size) {
  for (u32 i = 0; i < kWvFontN; i++)
    if ((kWvFonts[i].num != 0) == num && kWvFonts[i].size == size)
      return &kWvFonts[i];
  return 0;
}
const WvGlyph *glyph1(const WvFont *f, u32 cp);
// Hangul is kept at 16 and 12 px only (the library's size, 0.1.0-beta.8): a 18 px name takes the 16 px syllables, 14 px the 12 px ones
const WvGlyph *glyph(const WvFont *f, u32 cp) {
  const WvGlyph *g = glyph1(f, cp);
  if (g || !f || f->num || cp < 0x3131)
    return g;
  return glyph1(font(false, f->size >= 15 ? 16 : 12), cp);
}
const WvGlyph *glyph1(const WvFont *f, u32 cp) {
  if (!f)
    return 0;
  int lo = 0, hi = (int)f->n - 1;
  while (lo <= hi) {
    int mid = (lo + hi) >> 1;
    u32 v = f->g[mid].cp;
    if (v == cp)
      return &f->g[mid];
    if (v < cp)
      lo = mid + 1;
    else
      hi = mid - 1;
  }
  return 0;
}
// next code point of UTF-8 text (0 at the end)
u32 nextCp(const char *&s) {
  const u8 *p = (const u8 *)s;
  if (!*p)
    return 0;
  u32 c = *p++;
  if (c >= 0xF0 && p[0] && p[1] && p[2]) {
    c = ((c & 7) << 18) | ((p[0] & 63) << 12) | ((p[1] & 63) << 6) | (p[2] & 63);
    p += 3;
  } else if (c >= 0xE0 && p[0] && p[1]) {
    c = ((c & 15) << 12) | ((p[0] & 63) << 6) | (p[1] & 63);
    p += 2;
  } else if (c >= 0xC0 && p[0]) {
    c = ((c & 31) << 6) | (p[0] & 63);
    p += 1;
  } else if (c >= 0x80) {
    c = '?';
  }
  s = (const char *)p;
  return c;
}
int textW(const WvFont *f, const char *s) {
  int w = 0;
  for (u32 cp; (cp = nextCp(s));) {
    const WvGlyph *g = glyph(f, cp);
    w += g ? g->adv : (f ? (int)f->size >> 1 : 0);
  }
  return w;
}
// 1.0.18: where the ink of a text starts and ends, from the glyphs' lit bits (a glyph's box can hold blank columns): x from the
// pen's start, r one past the last lit column (l = r = 0: nothing lit)
void bitsCols(const u8 *bits, int w, int h, int &first, int &last) {  // the first and last column with a lit bit (first > last: none)
  const int rowBytes = (w + 3) >> 2;
  first = w, last = -1;
  for (int j = 0; j < h; j++)
    for (int i = 0; i < w; i++)
      if ((bits[j * rowBytes + (i >> 2)] >> (6 - 2 * (i & 3))) & 3) {
        if (i < first) first = i;
        if (i > last) last = i;
      }
}
void textInk(const WvFont *f, const char *s, int &l, int &r) {
  int x = 0;
  l = 1 << 20, r = 0;
  for (u32 cp; (cp = nextCp(s));) {
    const WvGlyph *g = glyph(f, cp);
    if (g && g->w) {
      int a, b;
      bitsCols(kWvData + ((u32)g->offHi << 16 | g->offLo), g->w, g->h, a, b);
      if (a <= b) {
        if (x + g->bx + a < l) l = x + g->bx + a;
        if (x + g->bx + b + 1 > r) r = x + g->bx + b + 1;
      }
    }
    x += g ? g->adv : (f ? (int)f->size >> 1 : 0);
  }
  if (r == 0)
    l = 0;
}
// align: 0 left, 1 centre, 2 right of x; y = baseline. Returns the end x.
int text(const WvFont *f, int x, int y, const char *s, u16 c, int align = 0) {
  if (!f)
    return x;
  if (align) {
    int w = textW(f, s);
    x -= align == 1 ? (w >> 1) : w;
  }
  for (u32 cp; (cp = nextCp(s));) {
    const WvGlyph *g = glyph(f, cp);
    if (!g) {
      x += f->size >> 1;
      continue;
    }
    if (g->w)
      blitBits(kWvData + ((u32)g->offHi << 16 | g->offLo), g->w, g->h, x + g->bx, y + g->by, c);
    x += g->adv;
  }
  return x;
}

// ---- small string helpers (no libc)
u32 slen(const char *s) {
  u32 n = 0;
  while (s[n])
    n++;
  return n;
}
void scopy(char *d, u32 cap, const char *s, u32 n = ~0u) {
  u32 i = 0;
  for (; i + 1 < cap && s[i] && i < n; i++)
    d[i] = s[i];
  d[i] = 0;
}
void scat(char *d, u32 cap, const char *s) {
  u32 n = slen(d);
  scopy(d + n, cap > n ? cap - n : 0, s);
}
void utoa(char *d, u32 cap, u32 v) {
  char t[12];
  int n = 0;
  do {
    t[n++] = (char)('0' + v % 10);  // constant divisions only
    v /= 10;
  } while (v && n < 11);
  u32 i = 0;
  while (n && i + 1 < cap)
    d[i++] = t[--n];
  d[i] = 0;
}
bool endsWith(const char *s, const char *e) {
  u32 a = slen(s), b = slen(e);
  if (b > a)
    return false;
  for (u32 i = 0; i < b; i++)
    if (s[a - b + i] != e[i])
      return false;
  return true;
}

// a distance in metres -> number and unit ("923" "m", "1.2" "km")
void fmtDist(u32 m, char *num, u32 cap, const char **unit) {
  if (m < 1000) {
    utoa(num, cap, m);
    *unit = "m";
    return;
  }
  u32 t = (m + 50) / 100;  // tenths of a km
  char a[12];
  utoa(a, sizeof a, t / 10);
  scopy(num, cap, a);
  scat(num, cap, ".");
  char b[2] = { (char)('0' + t % 10), 0 };
  scat(num, cap, b);
  *unit = "km";
}
// number (NUM font) then its unit (text font) right after it; returns the end x
int dist(int x, int y, const char *num, const char *unit, u32 nsz, u32 usz, u16 c) {
  int e = text(font(true, nsz), x, y, num, c);
  e += 1;
  return text(font(false, usz), e, y, unit, c);
}
int distW(const char *num, const char *unit, u32 nsz, u32 usz) {
  return textW(font(true, nsz), num) + 1 + textW(font(false, usz), unit);
}

// ---- names (docs/LOG_FINDINGS.md, renderer/names.py)
bool isDistance(const char *s) {  // "325m", "1.5km", " 14 m": not a name
  while (*s == ' ')
    s++;
  if (*s < '0' || *s > '9')
    return false;
  while ((*s >= '0' && *s <= '9') || *s == '.' || *s == ',')
    s++;
  while (*s == ' ')
    s++;
  const char *u[] = { "km", "m", "mi", "ft", "yd" };
  for (u32 i = 0; i < 5; i++) {
    u32 n = slen(u[i]), k = 0;
    while (k < n && (s[k] | 0x20) == u[i][k])
      k++;
    if (k == n) {
      const char *r = s + n;
      while (*r == ' ')
        r++;
      if (!*r)
        return true;
    }
  }
  return false;
}
// "A, B 방면" -> "A 방면"
void firstDirection(const char *s, char *out, u32 cap) {
  u32 i = 0;
  while (s[i] && s[i] != ',')
    i++;
  if (!s[i]) {
    scopy(out, cap, s);
    return;
  }
  while (i && s[i - 1] == ' ')
    i--;
  scopy(out, cap, s, i);
  if (endsWith(s, "방면"))
    scat(out, cap, " 방면");
}
// s cut at whole code points until it fits maxw in font f with "…" after it; returns size
u32 fitCut(const char *s, const WvFont *f, u32 size, int maxw, char *out, u32 cap) {
  scopy(out, cap, s);
  for (u32 n = slen(out); n; n = slen(out)) {
    char t[240];
    scopy(t, sizeof t, out);
    scat(t, sizeof t, "…");
    if (textW(f, t) <= maxw) {
      scopy(out, cap, t);
      return size;
    }
    u32 k = n - 1;
    while (k && ((u8)out[k] & 0xC0) == 0x80)
      k--;
    out[k] = 0;
  }
  scopy(out, cap, "…");
  return size;
}
// the song line (and the no-route position row): the whole text at 16, 14 or 12 px, else cut with an ellipsis at 12 px
u32 fitSong(const char *s, int maxw, char *out, u32 cap) {
  static const u32 sizes[] = { 16, 14, 12 };
  for (u32 i = 0; i < 3; i++)
    if (textW(font(false, sizes[i]), s) <= maxw) {
      scopy(out, cap, s);
      return sizes[i];
    }
  return fitCut(s, font(false, 12), 12, maxw, out, cap);
}
// a name: the largest size that fits (sizes high to low) down to fullMin, then the first direction, then '…'.
// over != 0 (0.2.0-beta.14, the user: "…" should scroll instead): where it would be cut, the whole name at scrollSz, *over = how
// much wider than maxw it is (the caller scrolls it); else *over = 0
u32 fitName(const char *name, int maxw, const u32 *sizes, u32 ns, u32 fullMin, char *out, u32 cap, int *over = 0,
            u32 scrollSz = 14, bool whole = false) {
  if (over)
    *over = 0;
  for (u32 i = 0; i < ns; i++)
    if (sizes[i] >= fullMin && textW(font(false, sizes[i]), name) <= maxw) {
      scopy(out, cap, name);
      return sizes[i];
    }
  if (whole && over) {  // 1.0.32: never shortened, never smaller: the whole name at scrollSz, sliding (the current turn's name)
    scopy(out, cap, name);
    *over = textW(font(false, scrollSz), name) - maxw;
    return scrollSz;
  }
  char first[160];
  firstDirection(name, first, sizeof first);
  for (u32 i = 0; i < ns; i++)
    if (textW(font(false, sizes[i]), first) <= maxw) {
      scopy(out, cap, first);
      return sizes[i];
    }
  if (over) {
    scopy(out, cap, name);
    *over = textW(font(false, scrollSz), name) - maxw;
    return scrollSz;
  }
  return fitCut(first, font(false, sizes[ns - 1]), sizes[ns - 1], maxw, out, cap);
}

// ---- maneuvers
// kRound + 0..7: roundabout exits -135, -90, -45, 0, 45, 90, 135, 180 degrees (gen_assets RB_EXITS)
// kExitLeft / kExitRight: an exit (off-ramp): the grey main road (exitRoad) with the white exit arrow over it
enum Kind { kStraight, kLeft, kRight, kSlightLeft, kSlightRight, kUturn, kArrive, kRound, kExitLeft = kRound + 8, kExitRight, kForkLeft, kForkRight, kScene };
// 1.1.26 (the user's drawings, 12/27): kScene + kWvSc_*: a tunnel, underpass or overpass (진입: into it; 옆길 _R / _L: the side road
// beside it) or a toll gate, chosen by sceneOf from the maneuver's words; drawn as a colour scene with the arrow over it (wvscene.h).
// a lane's angle (degrees, 0 straight, + right) as a lane-arrow bit: 1 left, 2 straight, 4 right, 8 U-turn
inline u32 laneDir(int a) { return a <= -135 || a >= 135 ? 8u : a < -20 ? 1u : a > 20 ? 4u : 2u; }
// Where an arrow mask of a kind is wanted (the next turn's row, the masks below), plainKind gives the plain arrow it stands for.
int plainKind(int k) {
  if (k < kScene)
    return k;
  switch (k - kScene) {
  case kWvSc_TUNNEL_SIDE_R: case kWvSc_UNDER_SIDE_R: case kWvSc_OVER_SIDE_R: return kSlightRight;
  case kWvSc_TUNNEL_SIDE_L: case kWvSc_UNDER_SIDE_L: case kWvSc_OVER_SIDE_L: return kSlightLeft;
  default: return kStraight;
  }
}
// s holds w (UTF-8 bytes; no libc)
bool hasWord(const char *s, const char *w) {
  if (!s || !w || !*w)
    return false;
  for (; *s; s++) {
    const char *a = s, *b = w;
    while (*a && *b && *a == *b)
      a++, b++;
    if (!*b)
      return true;
  }
  return false;
}
bool isArrival(u32 t) { return t == 10 || t == 12 || t == 24 || t == 25 || t == 27; }
int kindOf(u32 type, int angle, u32 side) {
  bool lht = side == 1;
  switch (type) {
  case 1: case 20: case 47: return kLeft;
  case 2: case 21: case 48: return kRight;
  case 49: return kSlightLeft;
  case 50: return kSlightRight;
  case 13: case 52: return kForkLeft;   // 1.1.30 (the user: the old release's fork arrow): keep left / change highway left, not a slight turn
  case 14: case 53: return kForkRight;
  case 22: return kExitLeft;   // highway off-ramp left
  case 23: return kExitRight;  // highway off-ramp right
  case 4: case 18: case 19: case 26: return kUturn;
  case 8: return angle < 0 ? kExitLeft : angle > 0 ? kExitRight : (lht ? kExitLeft : kExitRight);  // off-ramp
  case 9: return angle < 0 ? kSlightLeft : angle > 0 ? kSlightRight : kStraight;
  default: break;
  }
  if (isArrival(type))
    return kArrive;
  if (type == 6 || type == 7 || (type >= 28 && type <= 46)) {  // roundabout: the exit nearest the angle
    if (angle >= 158 || angle <= -158)
      return kRound + 7;
    int i = (angle + 135 + 22) / 45;  // angle -157..157 -> 0..6 (no division by a variable)
    return kRound + (i < 0 ? 0 : i > 6 ? 6 : i);
  }
  return kStraight;
}
// 1.1.26: a straight on, a slight turn or a fork, an exit whose words name a tunnel, an underpass, an overpass or a toll gate (the
// maneuver's description, else its road) -> its picture: 진입 for straight on (into it), 옆길 for the others (the side road beside it,
// to their side), or "옆길" in the words (to the side of the exit angle, else the right). Every other kind, or no such word: as it was.
int sceneOf(int k, const char *desc, const char *road, int angle) {
  // 1.1.31 (the user 12/28: "반여고가교 방면" came as a left / right turn): a turn whose words name an overpass goes up onto it while
  // turning: the overpass's 옆길 to that side
  if (k == kLeft || k == kRight) {
    if (hasWord(desc, "고가") || hasWord(road, "고가"))
      return kScene + kWvSc_OVER_IN + (k == kLeft ? 2 : 1);
    return k;
  }
  if (k != kStraight && k != kSlightLeft && k != kSlightRight && k != kExitLeft && k != kExitRight && k != kForkLeft && k != kForkRight)
    return k;
  const char *t[2] = { desc, road };
  for (int i = 0; i < 2; i++) {
    const char *s = t[i];
    if (hasWord(s, "톨게이트") || hasWord(s, "요금소") || hasWord(s, "영업소"))
      return k == kStraight ? kScene + kWvSc_TOLL : k;
    int base = hasWord(s, "지하차도") ? kWvSc_UNDER_IN : hasWord(s, "터널") ? kWvSc_TUNNEL_IN : hasWord(s, "고가") ? kWvSc_OVER_IN : -1;
    if (base < 0)
      continue;
    bool side = k != kStraight || hasWord(s, "옆길");
    if (!side)
      return kScene + base;
    bool left = k == kSlightLeft || k == kExitLeft || k == kForkLeft || (k == kStraight && angle < 0);
    return kScene + base + (left ? 2 : 1);  // _IN, _SIDE_R, _SIDE_L in wvscene.h's order
  }
  return k;
}
int bigMask(int k, bool cam) {
  k = plainKind(k);
  static const int big[] = { kWv_BIG_STRAIGHT, kWv_BIG_LEFT, kWv_BIG_RIGHT, kWv_BIG_SLIGHT_LEFT, kWv_BIG_SLIGHT_RIGHT,
                             kWv_BIG_UTURN, kWv_BIG_ARRIVE, kWv_BIG_RBM135, kWv_BIG_RBM90, kWv_BIG_RBM45, kWv_BIG_RB0,
                             kWv_BIG_RB45, kWv_BIG_RB90, kWv_BIG_RB135, kWv_BIG_RB180, kWv_BIG_EXITARROW_LEFT,
                             kWv_BIG_EXITARROW_RIGHT, kWv_BIG_FORK_LEFT, kWv_BIG_FORK_RIGHT };
  static const int camm[] = { kWv_CAM_STRAIGHT, kWv_CAM_LEFT, kWv_CAM_RIGHT, kWv_CAM_SLIGHT_LEFT, kWv_CAM_SLIGHT_RIGHT,
                              kWv_CAM_UTURN, kWv_CAM_ARRIVE, kWv_CAM_RBM135, kWv_CAM_RBM90, kWv_CAM_RBM45, kWv_CAM_RB0,
                              kWv_CAM_RB45, kWv_CAM_RB90, kWv_CAM_RB135, kWv_CAM_RB180, kWv_CAM_EXITARROW_LEFT,
                              kWv_CAM_EXITARROW_RIGHT, kWv_CAM_FORK_LEFT, kWv_CAM_FORK_RIGHT };
  return cam ? camm[k] : big[k];
}
int smallMask(int k) {
  k = plainKind(k);
  static const int sm[] = { kWv_SMALL_STRAIGHT, kWv_SMALL_LEFT, kWv_SMALL_RIGHT, kWv_SMALL_SLIGHT_LEFT,
                            kWv_SMALL_SLIGHT_RIGHT, kWv_SMALL_UTURN, kWv_SMALL_ARRIVE, kWv_SMALL_RBM135, kWv_SMALL_RBM90,
                            kWv_SMALL_RBM45, kWv_SMALL_RB0, kWv_SMALL_RB45, kWv_SMALL_RB90, kWv_SMALL_RB135, kWv_SMALL_RB180,
                            kWv_SMALL_EXITARROW_LEFT, kWv_SMALL_EXITARROW_RIGHT, kWv_SMALL_FORK_LEFT, kWv_SMALL_FORK_RIGHT };
  return sm[k];
}
// an exit's grey main road (0: big, 1: camera layout, 2: small), -1 for other kinds; drawn over the white exit arrow
int exitRoad(int k, int size) {
  if (k != kExitLeft && k != kExitRight)
    return -1;
  static const int m[3][2] = { { kWv_BIG_EXITROAD_LEFT, kWv_BIG_EXITROAD_RIGHT }, { kWv_CAM_EXITROAD_LEFT, kWv_CAM_EXITROAD_RIGHT },
                               { kWv_SMALL_EXITROAD_LEFT, kWv_SMALL_EXITROAD_RIGHT } };
  return m[size][k == kExitRight];
}
inline u16 cRoad() { return rgb(120, 120, 120); }
// lanes: dirs bits L 1, S 2, R 4, U-turn 8 -> the LANE_DIRS order of gen_assets (L, S, R, LS, SR, LR, LSR, U, UL, US, ULS; a
// U-turn with a right arm drops the right). One set of 11 masks per lane count, the sets in a row from first (lanes n0 .. 8).
int laneId(int first, u32 n0, u32 n, u32 bits) {
  static const int combo[16] = { -1, 0, 1, 3, 2, 5, 4, 6, 7, 8, 9, 10, 7, 8, 9, 10 };
  if (n < n0 || n > 8 || !bits || bits > 15)
    return -1;
  return first + (int)(n - n0) * 11 + combo[bits];
}
int laneMask(u32 n, u32 bits) { return laneId(kWv_LANE1_L, 1, n, bits); }    // x 158, 88 px
int laneMaskC(u32 n, u32 bits) { return laneId(kWv_LANEC4_L, 4, n, bits); }  // a camera, 4+ lanes: x 100, 146 px
int laneMaskW(u32 n, u32 bits) { return laneId(kWv_LANEF5_L, 5, n, bits); }  // no camera, 5+ lanes: x 56, 190 px
int laneMaskS(u32 bits) { return laneId(kWv_LANES_L, 1, 1, bits); }          // 1.0.29: a section's lanes, the next-turn row, 20 x 24
int laneMaskT(u32 bits) { return laneId(kWv_LANET_L, 1, 1, bits); }          // 1.0.32: the same, 16 x 24 (7 and 8 lanes)

// ---- the state that makes one picture
struct View {
  int kind;
  char dNum[12];
  const char *dUnit;
  char name[160];
  char eta[20], remNum[16], remUnit[8];
  u32 nl;
  u8 laneBits[8], laneRec[8];
  bool cam, camOver;
  u32 camLimit;
  int camKind;   // 12/26 (screen camera): 0 none, 1 이동식, 2 박스형, 3 구간, 4 후면, 5 신호
  bool camPass;  // the camera is being passed (the screen's "통과중"): the word in place of the distance
  char camNum[12];
  const char *camUnit;
  bool sec, secOver;
  u32 secLimit, secAvg, secFrac;  // secFrac 0..96 (the bar's length)
  char secNum[12];
  const char *secUnit;
  bool next;
  int nKind;
  char nNum[12];
  const char *nUnit;
  char nName[160];
  char song[200];  // "가수 - 제목" for 5 s after the song changed: drawn in place of the next-turn row
  bool art;        // the song's album art in place of the note
  u8 artRgb[WV_ART ? 20 * 20 * 3 : 1];  // WV_ART 0: no album art on the device (the arrays are never read then)
  bool free;       // no route: camera / section top left, the road in the middle, the song below
  bool lim;        // no route, speeding without a camera: the speed limit sign alone
  u32 limVal;
  char road[160];   // no route: "동 · 도로" under the divider
  char drive[12];   // no route: driving time "h:mm" at the right of that row
  bool center;      // no route, nothing in the middle (the menu's Clear): the camera / section centred and larger
  bool np;          // no route, no car: the song playing now above the divider (art 48 x 48, artist, title)
  bool npArt;
  char npArtist[128], npTitle[128];
  u8 npRgb[WV_ART ? 48 * 48 * 3 : 1];
  u8 rbExit;        // a roundabout's exit number (iAP2 types 28..46: 1..19), 0 none: written in the ring
  bool blink;       // within 50 m of a turn: this picture white in 0x13, green in 0x14, shown in turn
  bool green;       // the turn arrow green (the blink's other phase)
  bool carMove;     // no route: the car drives right to left (carX), else it stands in the middle
  int carX;
  u8 car;           // no route: the car standing on the divider (switch wideview_car), 0 none, 1.. f56 f55 f57 f54 f60
  u8 tag;           // the line at the top (switch wideview_tag): 0 Made by. Musthav (no file), 1 MINI. NOT NORMAL ("nn"),
                    // 2 MINI. BIG LOVE ("love"), 3 nothing ("off") — 12/19
  u8 theme;         // 12/19 no-route theme (switch wideview_theme): 0 plain, 1 winter ("winter": a snowman left on the divider, snow
                    // falling), 2 British ("uk": Westminster across the line behind the car), 3..8 계절(12/20: 봄 도쿄·한옥,
                    // 여름 해변·뉴욕, 가을 은행나무·시골 — 바탕만)
  u32 snowMs;       // the clock for the falling snow (ms)
  bool songMid;     // 12/19: the menu's middle is "the song always" (no car): the winter theme leaves the snowman out, the snow stays
  u8 carPaint;      // beta.19: 0 the line art, 1.. the model's paint (wvcars.h, switch wideview_color_<model>)
  // the climate (0.2.0-beta.4), for 4 s after it changed: in place of the row under the divider (before the song). Each part is
  // drawn only when known: temperatures in tenths of a degree (-1 unknown, 0 LO, 999 HI), on/off -1 / 0 / 1, levels -1 / 0..n
  bool clim;
  int climDT, climPT, climAc, climAuto, climFan, climSeatL, climSeatR, climWheel;
  // Sport mode (0.2.0-beta.5): the row under the divider is the rev counter, the divider red
  bool tacho;
  u32 rpm;  // in 100s (the picture changes per 100 rpm at most)
  bool rpmNone;  // beta.18: Sport, the revs not known (the DME has not answered): the bar unlit, "--" for the number
  bool shift, shiftOn;  // beta.29: at or over the menu's shift revs the lit segments flash white (shiftOn), their colours between
  bool eco;  // Green mode (0.2.0-beta.12): the divider green
  bool sport;  // Sport mode without the revs (0.2.0-beta.17: they are not on MOST): the divider red, the row as it is
  // a name too long for its box scrolls (0.2.0-beta.14): how far it has moved left, in px (rgwide.cpp sets it from the time and
  // nameOver / nNameOver below); 0 = its start
  int nameScroll, nNameScroll;
  int songScroll;  // beta.41: the song row's name, as the next turn's (18 / 16 px, then scrolling at 16)
  // the gear (0.2.0-beta.35, the user's design 12/17): a box in the arrival column (with a route) or at the top right (without).
  // S and M stay while selected, the others for 4 s after a change (rgwide.cpp decides). gear: 0 none, then kGear* below;
  // gearNum the gear's number beside S / M (0 none), gearRaw the car's value for kGearRaw (not known yet: shown as its number, grey)
  u8 gear, gearNum, gearRaw;
  u8 mode;  // beta.42: the driving mode's word at the divider's right end (modeWord): 0 none, 1 mid, 2 green, 3 sports
  bool gearUp, gearDown;  // M: just shifted up / down (the triangle at the right lit)
  // 1.0.11 (the user 12/21: "변속 게이지 덱처럼 그 화면만, rpm 반응 최대한 빠르게"): switch hud_shiftview = the whole picture is the
  // shift gauge (drawShift): the shift lamps, the revs in big digits, the gear, the sweep bar. rgwide.cpp fills these alone.
  bool shiftView;
  u32 svRpm;       // the revs, in 10s (the number); 0 with svNone
  bool svNone;     // the revs not known: "----", the bar and the lamps dark
  u32 svBar;       // lit segments of the bar (0..kSvBarN), from the revs a little ahead (rgwide.cpp: the latency made up)
  u32 svLamps;     // lit lamps 0..12 (the last 2000 rpm before the shift revs)
  bool svShift;    // at / over the shift revs: everything red
  bool svFlashOff; // the shift's dark phase (the lamps off)
  u32 svTarget;    // the shift revs, in 100s (the marker over the bar)
  u8 svGearN;      // the engaged gear's number (forward), 0 none; the gear itself in gear / gearNum (gearBox, 1.0.12)
};
const u32 kSvBarN = 28;  // the shift gauge's bar: 28 segments of 250 rpm, 0..7000
enum { kGearP = 1, kGearR, kGearN, kGearD, kGearS, kGearM, kGearRaw };

void songRow(const View &v);
void gearBox(const View &v, int x0, int y0);
void climateRow(const View &v);
void tachoRow(const View &v);
void drawFree(const View &v);
void bigSign(int x, int y, bool large, u32 limit, bool over);
void signSized(int x, int y, int d, int did, int fid, u32 sz2, u32 sz3, u32 limit, bool over);
void secBlock(const View &v, int sx, int sy, int x0, int x1, int ya, int yb, int yr, bool big = false);
// the roundabout's exit number in the ring, centred on (cx, cy)
void ringNumber(const View &v, int cx, int cy) {
  if (!v.rbExit || v.kind < kRound || v.kind > kRound + 7)
    return;
  char t[4];
  utoa(t, sizeof t, v.rbExit);
  const WvFont *f = font(true, v.rbExit >= 10 ? 11 : 15);
  text(f, cx, cy + (v.rbExit >= 10 ? 4 : 6), t, v.green ? cGreen() : cWhite(), 1);
}
// The cluster's own speed ("0 km/h") sits over the picture's left edge in the row under the divider: the next turn's arrow was under
// "km/h" (car 12/16), so that row starts at kRowX. Above the divider everything keeps its place (the user, 0.2.0-beta.15).
enum { kTopX = 4, kRowX = 30, kEtaCx = 219 };  // beta.40: 219 (was 222), room for the larger texts at the right edge
//   // kEtaCx: the arrival column at the divider's right end (the user)
struct Box {
  int x, y, w;
};
bool camLayout(const View &v) { return v.cam || v.sec || v.nl >= 5; }
// where the divider's mode word (mid / green / sports, at its right end) begins (1.1.1: one place for it); none shown: 250, so
// "stop 4 px before it" leaves the usual right edge 246
int modeWordX(const View &v) {
  if (v.mode < 1 || v.mode > 3)
    return 250;
  const WvMask &m = kWvMasks[kWv_MODE_MID + v.mode - 1];
  return 246 - (m.bx + (int)m.w);
}
// the current turn's name: draw() and rgwide.cpp's scrolling use the same box
Box topNameBox(const View &v) {
  const bool lanes = v.nl > 0;
  Box b;
  if (camLayout(v)) {
    int end = 4 + distW(v.dNum, v.dUnit, 24, 14);
    // 1.0.29: a section takes the whole top (no arrival column); 1.0.30: not over the gear's box (x 194.., down to y 79)
    b.x = end + 6, b.y = 81, b.w = (lanes || (v.sec && !v.gear) ? 246 : 154) - b.x;
  } else {
    b.x = kTopX + 56, b.y = 78;  // beta.42 (the user 12/17): 78 always (was 72 without lanes), nearer the divider
    b.w = lanes || !(v.eta[0] || v.remNum[0] || v.gear) ? 186 : kEtaCx - 30 - b.x;  // up to the arrival column (moved right: more room)
  }
  if (b.x + b.w > modeWordX(v) - 4)  // 1.0.32 (the user 12/25: a long name ran under "sports"): stop before the divider's mode word
    b.w = modeWordX(v) - 4 - b.x;
  return b;
}
Box nextNameBox(const View &v) {
  Box b;
  b.x = kRowX + 26 + distW(v.nNum, v.nUnit, 14, 10) + 7, b.y = 111, b.w = 246 - b.x;
  return b;
}
const u32 kNextSizes[3] = { 18, 16, 14 };
// 1.0.32 (the user 12/25: long names too small): the current turn's name at 18 or 16 px, else the whole of it sliding at 16
const u32 kTopName[2] = { 18, 16 };
// how much wider than its box the name is at the scrolling size (0: it fits, no scrolling)
int overOf(const char *name, const Box &b, const u32 *sizes, u32 ns, bool whole = false) {
  if (!name[0] || b.w <= 8)
    return 0;
  char t[180];
  int over;
  fitName(name, b.w, sizes, ns, whole ? 16 : 14, t, sizeof t, &over, whole ? 16 : 14, whole);
  return over > 0 ? over : 0;
}
int nameOver(const View &v) { return v.free ? 0 : overOf(v.name, topNameBox(v), kTopName, 2, true); }
bool nextRowShown(const View &v) { return !v.free && !v.clim && !v.song[0] && !v.tacho && v.next; }
int nNameOver(const View &v) { return nextRowShown(v) ? overOf(v.nName, nextNameBox(v), kNextSizes, 3) : 0; }
// a name in its box: whole if it fits, else at the scrolling size, moved left by scroll and clipped to the box
void nameIn(const char *name, const Box &b, const u32 *sizes, u32 ns, int scroll, u16 c, bool whole = false) {
  if (!name[0] || b.w <= 8)
    return;
  char t[180];
  int over;
  u32 sz = fitName(name, b.w, sizes, ns, whole ? 16 : 14, t, sizeof t, &over, whole ? 16 : 14, whole);
  if (over <= 0) {
    text(font(false, sz), b.x, b.y, t, c);
    return;
  }
  int sc = scroll < 0 ? 0 : scroll > over ? over : scroll;
  g_clipL = b.x, g_clipR = b.x + b.w;
  text(font(false, sz), b.x - sc, b.y, t, c);
  g_clipL = 0, g_clipR = W;
}

// beta.42 (the user 12/17): the driving mode's word in script at the divider's right end, the line running into it, in the line's
// colour; drawn last, over anything it meets (no background: only its strokes)
void modeWord(const View &v) {
  if (v.mode < 1 || v.mode > 3)
    return;
  const int id = kWv_MODE_MID + v.mode - 1;
  const int x = modeWordX(v), lead = x + kWvModeLead[v.mode - 1];
  const u16 c = v.mode == 3 ? cRed() : v.mode == 2 ? cGreen() : cWhite();
  for (int y = 87; y <= 88; y++)  // the line ends where the word begins
    for (int i = lead + 1; i < W; i++)
      if (i >= 0)
        g_px[y * W + i] = kBlack;
  mask(id, x, 88, c);
}
void drawRoute(const View &v);
void drawShift(const View &v);
void draw(const View &v) {
  if (v.shiftView) {  // 1.0.11: the shift gauge alone
    drawShift(v);
    return;
  }
  if (v.free)
    drawFree(v);
  else
    drawRoute(v);
  modeWord(v);
}
const char *camKindWord(int k) {  // the warning's kind, as the navigation screen labels it
  static const char *const w[6] = { "", "\xec\x9d\xb4\xeb\x8f\x99\xec\x8b\x9d", "\xeb\xb0\x95\xec\x8a\xa4\xed\x98\x95",
                                    "\xea\xb5\xac\xea\xb0\x84", "\xed\x9b\x84\xeb\xa9\xb4", "\xec\x8b\xa0\xed\x98\xb8" };
  return k > 0 && k < 6 ? w[k] : "";  // 이동식 박스형 구간 후면 신호
}
const char *const kPassWord = "\xed\x86\xb5\xea\xb3\xbc\xec\xa4\x91";  // 통과중
// the camera's distance, or "통과중" while it is passed; returns the end x
int camDistOrPass(const View &v, int x, int y, u32 nsz, u32 usz, u32 tsz, u16 c) {
  if (v.camPass)
    return text(font(false, tsz), x, y, kPassWord, c);
  return dist(x, y, v.camNum, v.camUnit, nsz, usz, c);
}
int camDistOrPassW(const View &v, u32 nsz, u32 usz, u32 tsz) {
  return v.camPass ? textW(font(false, tsz), kPassWord) : distW(v.camNum, v.camUnit, nsz, usz);
}
void drawRoute(const View &v) {
  clear();
  const u16 white = cWhite();
  const bool lanes = v.nl > 0;
  if (camLayout(v)) {  // the smaller arrow, the distance under it (with a camera, a section or 5 lanes and more)
    if (v.kind >= kScene)  // 1.1.26: the scene, its arrow over it (33 x 52, centred in the 44 x 52 box)
      scene(kWvScenes[v.kind - kScene][1], 9, 4, v.green ? cGreen() : white);
    else {
      mask(exitRoad(v.kind, 1), 4, 4, cRoad());  // an exit: the grey road first, the white exit over it
      mask(bigMask(v.kind, true), 4, 4, v.green ? cGreen() : white);
    }
    if (g_glow)  // 1.0.32: the smaller arrow too (a camera, a section, 5 lanes and more)
      glow(0, 0, 54, 60, v.green ? cGreen() : white, glowByDist(v.dNum, v.dUnit));
    if (v.kind >= kRound && v.kind <= kRound + 7)  // the ring's centre in the 44 x 52 picture (hudrender.ring_centre)
      ringNumber(v, 4 + kWvRbCamX[v.kind - kRound], 4 + kWvRbCamY);
    dist(4, 82, v.dNum, v.dUnit, 24, 14, white);
    if (v.cam && v.nl < 4) {  // 1.0.32 (the user 12/25): room enough: the 36 px sign, the distance in 24 px digits beside it
      signSized(56, 6, 36, kWv_DISC_S, kWv_FACE_S, 15, 14, v.camLimit, v.camOver);  // x 56..92; the lanes from x 158
      camDistOrPass(v, 96, 35, 24, 14, 16, v.camOver ? cRed() : white);
      if (v.camKind)  // 12/26: the kind under the sign, in the gap above the road name
        text(font(false, 12), 74, 55, camKindWord(v.camKind), white, 1);
    } else if (v.cam) {  // 4 lanes and more: the sign over its distance, the lanes from x 100
      // 1.1.8 (the user 12/26: too small): the 36 px sign of the roomy layout, the distance in 17 px digits under it
      signSized(56, 4, 36, kWv_DISC_S, kWv_FACE_S, 15, 14, v.camLimit, v.camOver);  // x 56..92
      int cw = camDistOrPassW(v, 17, 12, 16);
      camDistOrPass(v, 74 - (cw >> 1), 60, 17, 12, 16, v.camOver ? cRed() : white);
    } else if (v.sec) {  // 1.0.29 (the user 12/25): the section alone over the whole top, no arrival time / remaining / lanes
      secBlock(v, 60, 5, 108, v.gear ? kEtaCx - 30 : W - 4, 27, 35, 56);
    }
  } else {
    if (v.kind >= kScene)  // 1.1.26: the scene, its arrow over it (46 x 72)
      scene(kWvScenes[v.kind - kScene][0], kTopX, 8, v.green ? cGreen() : white);
    else {
      mask(exitRoad(v.kind, 0), kTopX, 8, cRoad());
      mask(bigMask(v.kind, false), kTopX, 8, v.green ? cGreen() : white);
    }
    if (g_glow)  // 1.0.31
      glow(kTopX - 6, 2, kTopX + 54, 86, v.green ? cGreen() : white, glowByDist(v.dNum, v.dUnit));
    if (v.kind >= kRound && v.kind <= kRound + 7)  // the ring's centre in the 46 x 72 picture (hudrender.ring_centre)
      ringNumber(v, kTopX + kWvRbBigX[v.kind - kRound], 8 + kWvRbBigY);
    dist(kTopX + 56, 40, v.dNum, v.dUnit, 26, 15, white);
  }
  nameIn(v.name, topNameBox(v), kTopName, 2, v.nameScroll, white, true);  // 1.0.32
  if (lanes && !v.sec) {  // 1.0.29: a section's lanes go under the divider
    static const int lw[9] = { 0, 88, 44, 29, 22, 17, 14, 12, 11 };
    static const int lwF[9] = { 0, 0, 0, 0, 0, 38, 31, 27, 23 };  // no camera, 5 lanes and more: from x 56 (gen_assets LANE_FREE_X0)
    static const int lwC[9] = { 0, 0, 0, 0, 36, 29, 24, 20, 18 };  // from x 100 (gen_assets LANE_CAM_X0)
    // no camera, 5 lanes and more (the distance went under the arrow): from x 56, right next to the arrow; a camera and 4 lanes or
    // more (its distance under the sign): from x 100; else from x 158 (the big distance beside the arrow, or the camera's beside its sign)
    const bool camRow = v.cam && v.nl >= 4, wide = !v.cam && v.nl >= 5;
    int w = camRow ? lwC[v.nl] : wide ? lwF[v.nl] : lw[v.nl], x0 = camRow ? 100 : wide ? 56 : 158;
    for (u32 i = 0; i < v.nl; i++) {
      int x = x0 + (int)i * w;
      int id = camRow ? laneMaskC(v.nl, v.laneBits[i]) : wide ? laneMaskW(v.nl, v.laneBits[i]) : laneMask(v.nl, v.laneBits[i]);
      mask(id, x, 8, v.laneRec[i] ? cGreen() : white);
      if (i + 1 < v.nl)
        for (int y = 8; y < 46; y += 6)
          rect(x + w, y, x + w, y + 2, white);
    }
  } else if (v.gear) {  // beta.35: the gear in place of the arrival column (the lanes come first)
    gearBox(v, kEtaCx - 25, 8);
  } else if (!v.sec && (v.eta[0] || v.remNum[0])) {  // 1.0.29: not with a section
    const int cx = kEtaCx;
    // beta.40 (the user 12/17: hard to read): the labels 13 px (were 12), the time and the distance 17 px (were 14, the unit 12, was 10)
    mask(kWv_L_ETA, cx - (maskW(kWv_L_ETA) >> 1), 18, white);
    text(font(true, 17), cx, 37, v.eta, white, 1);
    mask(kWv_L_REM, cx - (maskW(kWv_L_REM) >> 1), 55, white);
    int w = distW(v.remNum, v.remUnit, 17, 12);
    dist(cx - (w >> 1), 74, v.remNum, v.remUnit, 17, 12, white);
  }
  rect(0, 87, W - 1, 88, v.tacho || v.sport ? cRed() : v.eco ? cGreen() : white);  // Sport red, Green green
  if (v.clim) {  // the order under the divider: a climate change (4 s), a song change (5 s), Sport's rev counter, the next turn
    climateRow(v);
  } else if (v.song[0]) {
    songRow(v);
  } else if (v.tacho) {
    tachoRow(v);
  } else if (v.sec && lanes) {  // 1.0.29 (the user 12/25): a section has the top; its lanes in the next-turn row
    // 1.0.32 (the user 12/25, 8 lanes under "50 km/h"): right of the cluster's own speed (x 74..246), centred there; 7 and 8 lanes
    // narrower (21 / 24 px apart, 16 px lanes)
    static const int kPitch[9] = { 26, 26, 26, 26, 26, 26, 26, 24, 21 };
    const int n = v.nl > 8 ? 8 : (int)v.nl, pitch = kPitch[n], lw = pitch >= 24 && n < 7 ? 20 : 16;
    const int x0 = 74 + (int)udiv((u32)(172 - n * pitch), 2);
    for (int i = 0; i < n; i++) {
      int x = x0 + i * pitch + ((pitch - lw) >> 1);
      mask(lw == 20 ? laneMaskS(v.laneBits[i]) : laneMaskT(v.laneBits[i]), x, 91, v.laneRec[i] ? cGreen() : white);
      if (i + 1 < n)
        for (int y = 92; y < 114; y += 5)
          rect(x0 + (i + 1) * pitch, y, x0 + (i + 1) * pitch, y + 2, white);
    }
  } else if (v.next) {  // the turn after this one, in grey (0.2.0-beta.10; darker in beta.15: the HUD showed 170 grey near white)
    const u16 grey = rgb(135, 140, 146);  // beta.18: half way between beta.14's (170, 175, 182) and beta.15's (100, 104, 110)
    mask(exitRoad(v.nKind, 2), kRowX, 92, rgb(64, 67, 71));
    mask(smallMask(v.nKind), kRowX, 92, grey);
    dist(kRowX + 26, 111, v.nNum, v.nUnit, 14, 10, grey);
    nameIn(v.nName, nextNameBox(v), kNextSizes, 3, v.nNameScroll, grey);
  } else {
    mask(smallMask(kArrive), kRowX, 92, white);
    mask(kWv_L_ARRIVED, kRowX + 26, 111, white);
  }
}

// the gear's box, 50 x 71 from (x0, y0), in MINI paints (beta.39, the user 12/17; device/art/cars_color/colors.json, the F56's):
// P Island Blue, R Zesty Yellow, N Pepper White, D British Racing Green, S Volcanic Orange, M Chili Red; the letter alone in 52 px, or with the
// gear's number: the letter small at the top left, the number in 44 px; M's triangles at the right
inline u16 cGear(u32 g) {
  return g == kGearP ? rgb(29, 122, 172) : g == kGearR ? rgb(255, 255, 92) : g == kGearD ? rgb(36, 103, 63) : g == kGearN ? rgb(255, 255, 250)
       : g == kGearS ? rgb(255, 186, 26) : g == kGearM ? rgb(226, 23, 31) : rgb(150, 155, 160);
}
void gearBox(const View &v, int x0, int y0) {
  if (!v.gear)
    return;
  const int x1 = x0 + 49, y1 = y0 + 70;
  const u16 c = cGear(v.gear), white = cWhite();
  // beta.42 (the user 12/17): no black fill: the car driving under the box (no route) stays visible through it
  rect(x0 + 2, y0, x1 - 2, y0 + 1, c);  // the frame, 2 px, its corners cut
  rect(x0 + 2, y1 - 1, x1 - 2, y1, c);
  rect(x0, y0 + 2, x0 + 1, y1 - 2, c);
  rect(x1 - 1, y0 + 2, x1, y1 - 2, c);
  rect(x0 + 1, y0 + 1, x0 + 2, y0 + 2, c), rect(x1 - 2, y0 + 1, x1 - 1, y0 + 2, c);
  rect(x0 + 1, y1 - 2, x0 + 2, y1 - 1, c), rect(x1 - 2, y1 - 2, x1 - 1, y1 - 1, c);
  static const char kL[] = " PRNDSM";
  char t[4];
  if (v.gear == kGearRaw) {  // a value not known yet: its number, grey
    utoa(t, sizeof t, v.gearRaw);
    text(font(true, v.gearRaw >= 10 ? 44 : 52), x0 + 25, y0 + (v.gearRaw >= 10 ? 52 : 54), t, c, 1);
    return;
  }
  if (!v.gearNum || v.gear < kGearD) {  // 1.0.12: D with its number as S / M (only the shift gauge gives D a number)
    t[0] = kL[v.gear], t[1] = 0;
    text(font(true, 52), x0 + 25, y0 + 54, t, c, 1);
    return;
  }
  t[0] = kL[v.gear], t[1] = 0;
  text(font(true, 17), x0 + 5, y0 + 18, t, c);
  utoa(t, sizeof t, v.gearNum);
  text(font(true, 44), x0 + 26, y0 + 58, t, white, 1);
  if (v.gear == kGearM) {  // the triangles, 9 x 6, at the right: up at the top, down at the bottom
    const u16 dim = rgb(95, 95, 95), up = v.gearUp ? white : dim, dn = v.gearDown ? white : dim;
    const int cx = x1 - 8;
    for (int i = 0; i < 6; i++) {
      rect(cx - i * 4 / 5, y0 + 5 + i, cx + i * 4 / 5, y0 + 5 + i, up);
      rect(cx - i * 4 / 5, y1 - 5 - i, cx + i * 4 / 5, y1 - 5 - i, dn);
    }
  }
}

// the song row's "가수 - 제목" (0.2.0-beta.41, the user: too small, and it can scroll as the next turn's name): always 18 px, a long
// line scrolling (songOver: how much wider than its box; rgwide.cpp keeps the row up until it has gone by)
const int kSongX = kRowX + 26;
u32 songSize(const char *s, int *over) {  // the user (12/17): one size for every song, 18 px; a longer one scrolls at 18
  const int maxw = 246 - kSongX;
  int w = textW(font(false, 18), s);
  *over = w > maxw ? w - maxw : 0;
  return 18;
}
int songOver(const View &v) {
  if (!v.song[0])
    return 0;
  int over;
  songSize(v.song, &over);
  return over;
}
// the song row under the divider: album art (else the note) and "가수 - 제목"
void songRow(const View &v) {
  const u16 white = cWhite();
  if (v.art)  // album art, 20 x 20, where the note goes
    for (int y = 0; y < 20; y++)
      for (int x = 0; x < 20; x++) {
        const u8 *p = v.artRgb + (y * 20 + x) * 3;
        g_px[(93 + y) * W + kRowX - 1 + x] = rgb(p[0], p[1], p[2]);
      }
  else
    mask(kWv_PLAYER, kRowX + 2, 91, white);  // the music player (the user's drawing), in place of the note (0.2.0-beta.13)
  int over;
  u32 sz = songSize(v.song, &over);
  if (over <= 0) {
    text(font(false, sz), kSongX, 111, v.song, white);
    return;
  }
  int sc = v.songScroll < 0 ? 0 : v.songScroll > over ? over : v.songScroll;
  g_clipL = kSongX, g_clipR = 246;
  text(font(false, sz), kSongX - sc, 111, v.song, white);
  g_clipL = 0, g_clipR = W;
}

// the climate row under the divider (y 89..116), as the head unit's own climate pop-up has it: the driver's temperature left, the
// passenger's right; between them A/C over AUTO, the steering wheel, the two seats with their heating level as dots, the fan's bars.
// Colours: temperatures blue (23° and below) or red (24° and above), deeper the further from 23-24°; A/C and AUTO green when on, else grey;
// the steering wheel red when heated, else grey; a seat yellow / orange / red for 1 / 2 / 3, else grey; the fan white. Off = grey;
// a part not known is left out and the rest keep their places.
inline u16 cClimOn() { return rgb(255, 140, 30); }
inline u16 cClimOff() { return rgb(110, 115, 122); }
// the temperature's colour: 23° and below light blue, deeper towards 16° (LO the deepest); 24° and above light red, deeper towards
// 28° (HI the deepest); 23.5° still blue
u16 climTempColor(int t) {
  if (t == 0 || (t > 0 && t < 240)) {
    int k = t == 0 ? 70 : t >= 230 ? 0 : t <= 160 ? 70 : 230 - t;  // 0 light .. 70 deep
    return rgb((u32)(165 - k * 135 / 70), (u32)(210 - k * 115 / 70), 255);
  }
  int k = t >= 280 ? 40 : t <= 240 ? 0 : t - 240;  // 0 light .. 40 deep (HI 999: the deepest)
  return rgb((u32)(255 - k * 20 / 40), (u32)(165 - k * 135 / 40), (u32)(155 - k * 125 / 40));
}
const WvFont *climTempText(int t, char *b, u32 cap) {  // "24°" / "22.5°" / "LO" / "HI", and its font
  if (t == 0 || t >= 999) {
    scopy(b, cap, t == 0 ? "LO" : "HI");
    return font(false, 16);
  }
  utoa(b, cap, (u32)t / 10u);
  if (t % 10) {
    char f[4] = { '.', (char)('0' + t % 10), 0, 0 };
    scat(b, cap, f);
  }
  scat(b, cap, "\xc2\xb0");  // °
  return font(true, 17);  // 17 px (0.2.0-beta.14: the row starts after the speed, kRowX)
}
// 1.0.18: a temperature by its ink: the left one's ink from x, the right one's ink ending at x (inclusive); returns the ink's side
// towards the row's middle (left: one past its last lit column; right: its first), or x when not shown
int climTemp(int t, int x, bool right) {  // at baseline 109
  if (t < 0)
    return x;
  char b[12];
  const WvFont *f = climTempText(t, b, sizeof b);
  int il, ir;
  textInk(f, b, il, ir);
  int pen = right ? x + 1 - ir : x - il;
  text(f, pen, 109, b, climTempColor(t));
  return right ? pen + il : pen + ir;
}
// a seat's heating: 1 yellow, 2 orange, 3 red, off grey
u16 climSeatColor(int lv) {
  return lv >= 3 ? rgb(235, 35, 35) : lv == 2 ? rgb(255, 140, 30) : lv == 1 ? rgb(255, 215, 40) : cClimOff();
}
void climDots(int cx, int y, int level, int n) {  // n dots centred on cx, the first `level` lit in the level's colour
  for (int i = 0; i < n; i++) {
    int x = cx - (n * 5 - 2) / 2 + i * 5;
    rect(x, y, x + 2, y + 2, i < level ? climSeatColor(level) : cClimOff());
  }
}
void climateRow(const View &v) {  // 0.2.0-beta.14: from kRowX (the speed covers x 0..30), temperatures at 17 px
  // beta.18 (the user, 12/16): left to right the driver's temperature, the steering wheel's heating, the driver's seat, the fan, the
  // passenger's seat, A/C over AUTO, the passenger's temperature, with equal gaps between them (the parts the car sends: MOST has the
  // temperatures, AUTO and the fan so far; the seats, the A/C and the wheel are -1 and leave no hole)
  // 1.0.18 (the user 12/23: margins even, the wheel a little high): both temperatures' ink 3 px from the row's edges (kRowX on the
  // left, the picture's edge on the right), every part centred on y ~102.5 (wheel 94, fan's bars ending at 111), equal gaps between
  // the inks, the remainder spread to the pixel
  const int l = climTemp(v.climDT, kRowX + 3, false), r = climTemp(v.climPT, W - 4, true);  // 3 blank columns each side
  const WvFont *f10 = font(false, 10);
  int acL, acR, auL, auR;  // 1.0.18: the column by its ink (A/C and AUTO centred on it), so its gaps match the others'
  textInk(f10, "A/C", acL, acR);
  textInk(f10, "AUTO", auL, auR);
  int wTxt = 0;
  if (v.climAc >= 0)
    wTxt = acR - acL;
  if (v.climAuto >= 0 && auR - auL > wTxt)
    wTxt = auR - auL;
  // the parts in their order: 0 wheel, 1 driver's seat, 2 fan, 3 passenger's seat, 4 A/C and AUTO
  const int wd[5] = { v.climWheel >= 0 ? maskW(kWv_WHEEL) : 0, v.climSeatL >= 0 ? maskW(kWv_SEAT) : 0, v.climFan >= 0 ? 33 : 0,
                      v.climSeatR >= 0 ? maskW(kWv_SEAT) : 0, wTxt };
  int n = 0, sum = 0;
  for (int i = 0; i < 5; i++)
    if (wd[i])
      n++, sum += wd[i];
  if (!n)
    return;
  u32 d = r - l - sum > 0 ? (u32)(r - l - sum) : 0u;  // unsigned, constant divisors: no __aeabi_idiv / uidiv on the unit
  static const u32 inv[6] = { 0, 32768, 21846, 16384, 13108, 10923 };  // 65536 / (n + 1): the compiler would merge constant divisors
  const u32 step = d * inv[n];  // one gap in 1/65536 px; each part placed at its own share so the remainder is spread, not left at the end
  int k = 0, before = 0;
  for (int i = 0; i < 5; i++) {
    if (!wd[i])
      continue;
    int gx = (int)((step * (u32)++k) >> 16);
    if (gx < 2 * k)
      gx = 2 * k;
    int x = l + gx + before;
    before += wd[i];
    if (i == 0)  // the steering wheel's heating: on red, off grey
      mask(kWv_WHEEL, x, 94, v.climWheel > 0 ? cRed() : cClimOff());
    else if (i == 1 || i == 3) {  // a seat: its colour by the level, three dots under it
      int lv = i == 1 ? v.climSeatL : v.climSeatR;
      mask(kWv_SEAT, x, 91, climSeatColor(lv));
      climDots(x + 7, 112, lv, 3);
    } else if (i == 2)  // the fan: 7 bars rising to the right, the first `fan` filled white
      for (int b = 0; b < 7; b++) {
        int bx = x + b * 5, h = 4 + b * 2;
        rect(bx, 111 - h, bx + 2, 111, b < v.climFan ? cWhite() : cClimOff());
      }
    else {  // A/C over AUTO, centred in their column; one of them alone at the row's middle
      int cx2 = 2 * x + wd[4];  // twice the column's middle
      if (v.climAc >= 0)  // on green, off grey
        text(f10, (cx2 - acL - acR) >> 1, v.climAuto >= 0 ? 101 : 107, "A/C", v.climAc ? cGreen() : cClimOff());
      if (v.climAuto >= 0)
        text(f10, (cx2 - auL - auR) >> 1, v.climAc >= 0 ? 113 : 107, "AUTO", v.climAuto ? cGreen() : cClimOff());
    }
  }
}

// Sport mode: the rev counter under the divider (as an M cluster's bar): 21 slanted segments of one shape for 0..7000 rpm, lit up to
// the revs, each in its band's colour (light blue to 3000, blue to 5000, orange to 6000, red above), unlit ones a dark tone of it;
// 0..7 under them (6 and 7 red), the revs right ("3,400" over "rpm", red above 6000)
void tachoRow(const View &v) {
  // constant divisors only (the compiler multiplies; no __aeabi_uidiv)
  static const int N = 21, X0 = kRowX + 2, X1 = 196, Y0 = 93, H = 11, SK = 3;  // from kRowX: the speed covers x 0..30
  const u32 maxR = 70;  // 7000 rpm in 100s
  u32 lit = (v.rpm * N + maxR / 2) / maxR;
  for (int i = 0; i < N; i++) {
    u32 top = (u32)(i + 1) * maxR * 100u / N;  // the segment's upper end, rpm
    u16 on, off;
    if (top <= 3000)
      on = rgb(94, 200, 240), off = rgb(23, 54, 68);
    else if (top <= 5000)
      on = rgb(47, 111, 214), off = rgb(19, 37, 74);
    else if (top <= 6000)
      on = rgb(242, 106, 46), off = rgb(74, 34, 20);
    else
      on = rgb(235, 35, 35), off = rgb(74, 18, 18);
    int a = X0 + (int)((u32)i * (X1 - X0) / N), b = X0 + (int)((u32)(i + 1) * (X1 - X0) / N) - 2;
    for (int y = 0; y < H; y++) {  // a parallelogram leaning right: the top row SK px to the right of the bottom one
      int dx = SK - (y * SK + H / 2) / H;
      rect(a + dx, Y0 + y, b + dx, Y0 + y, (u32)i < lit ? (v.shift && v.shiftOn ? cWhite() : on) : off);
    }
  }
  const WvFont *t9 = font(false, 9);
  for (u32 k = 0; k <= 7; k++) {
    char d[2] = { (char)('0' + k), 0 };
    int x = X0 + (int)(k * (X1 - X0) / 7);
    text(t9, x, 115, d, k >= 6 ? cRed() : rgb(200, 204, 210), k ? 1 : 0);
  }
  char n[12];
  u32 r = v.rpm * 100u;
  if (v.rpmNone)
    scopy(n, sizeof n, "--");
  else if (r >= 1000) {
    utoa(n, sizeof n, r / 1000u);
    char t[5] = { ',', (char)('0' + r / 100u % 10u), '0', '0', 0 };
    scat(n, sizeof n, t);
  } else
    utoa(n, sizeof n, r);
  text(font(true, 15), W - 4, 106, n, r > 6000 ? cRed() : cWhite(), 2);
  text(t9, W - 4, 115, "rpm", rgb(138, 143, 150), 2);
}

// no route (free driving): the sign top left (camera, section or speeding), a section's bar stretched to the right edge;
// under the divider (always drawn) "동 · 도로" and the driving time, the song in their place for 5 s when it changes
// a speed sign of the larger size at (x, y): the red disc, the white face unless over, the limit centred
// the camera sign at (x, y): the red disc, the white face unless speeding, the limit centred. 1.0.32: any of the sizes (50 / 42 / 36)
void signSized(int x, int y, int d, int did, int fid, u32 sz2, u32 sz3, u32 limit, bool over) {
  mask(did, x, y, cRed());
  if (!over) {
    int fo = (d - maskW(fid)) >> 1;
    mask(fid, x + fo, y + fo, cWhite());
  }
  char l[8];
  utoa(l, sizeof l, limit);
  const u32 sz = limit >= 100 ? sz3 : sz2;
  text(font(true, sz), x + (d >> 1), y + (d >> 1) + (int)(sz * 7 / 20), l, over ? cWhite() : cDark(), 1);
}
void bigSign(int x, int y, bool large, u32 limit, bool over) {
  if (large)
    signSized(x, y, 50, kWv_DISC_L, kWv_FACE_L, 24, 17, limit, over);
  else
    signSized(x, y, 42, kWv_DISC_M, kWv_FACE_M, 17, 15, limit, over);
}
// 1.0.30: a section's block (routed top, and the cleared middle without a route): the larger sign at (sx, sy); from x0 "구간 평균 86 km/h"
// on baseline ya, the remaining section as a bar (y yb..yb+4) to x1, "남은 3.2km" right-aligned at x1 on baseline yr
void secBlock(const View &v, int sx, int sy, int x0, int x1, int ya, int yb, int yr, bool big) {
  // big (1.0.32, the user 12/25: no route, larger): the 50 px sign, 16 px words, 26 px average, a 6 px bar
  const u16 white = cWhite(), c = v.secOver ? cRed() : white;
  const WvFont *tl = font(false, big ? 16 : 12), *tu = big ? font(false, 15) : tl;
  const int bh = big ? 6 : 4;
  bigSign(sx, sy, big, v.secLimit, v.secOver);
  char a[8];
  utoa(a, sizeof a, v.secAvg);
  int e = text(tl, x0, ya, "\xea\xb5\xac\xea\xb0\x84 \xed\x8f\x89\xea\xb7\xa0", white) + 6;  // 구간 평균
  e = text(font(true, big ? 26 : 24), e, ya, a, c) + 3;
  text(tu, e, ya, "km/h", c);
  rect(x0, yb, x1, yb + bh, cBarBg());
  if (v.secFrac)
    rect(x0, yb, x0 + (int)udiv((int)v.secFrac * (x1 - x0), 96), yb + bh, c);
  int w = textW(tl, "\xeb\x82\xa8\xec\x9d\x80 ") + textW(tl, v.secNum) + 1 + textW(tl, v.secUnit);  // 남은
  int rx = text(tl, x1 - w, yr, "\xeb\x82\xa8\xec\x9d\x80 ", white);
  rx = text(tl, rx, yr, v.secNum, white) + 1;
  text(tl, rx, yr, v.secUnit, white);
}
// no route, nothing in the middle: the camera or section in the space above the divider, centred and larger
void centerWarn(const View &v) {  // in y 30..84: under the maker's line (baseline 22), above the divider (87)
  const u16 white = cWhite();
  if (v.cam) {  // the sign and its distance side by side, the pair centred
    // 1.0.32 (the user 12/25): larger: the 50 px sign, the distance in the gear's 44 px digits
    // 12/26: the screen's kind left of the sign (under it is the divider), centred with the pair
    const int kw = v.camKind ? textW(font(false, 16), camKindWord(v.camKind)) + 8 : 0;
    int gw = kw + 50 + 14 + (v.camPass ? textW(font(false, 16), kPassWord) : distW(v.camNum, v.camUnit, 44, 15)), x = ((W - gw) >> 1) + kw;
    bigSign(x, 32, true, v.camLimit, v.camOver);
    if (v.camPass)
      text(font(false, 16), x + 64, 64, kPassWord, v.camOver ? cRed() : white);
    else
      dist(x + 64, 74, v.camNum, v.camUnit, 44, 15, v.camOver ? cRed() : white);
    if (v.camKind)
      text(font(false, 16), x - 8, 64, camKindWord(v.camKind), white, 2);
  } else if (v.sec) {  // the sign; beside it "구간 평균 86 km/h", the remaining section as a bar, "남은 3.2km" under its end
    const int cw = 168, x = (W - (50 + 12 + cw)) >> 1;  // 1.0.32: larger (the user 12/25)
    int x1 = x + 62 + cw;
    if (x1 > modeWordX(v) - 4)  // 1.1.1: "남은 3.2km" (baseline 82) stops before the divider's mode word (it ran into "mid")
      x1 = modeWordX(v) - 4;
    secBlock(v, x, 32, x + 62, x1, 53, 60, 82, true);
  } else if (v.lim)  // speeding without a camera: the road's limit alone, centred
    bigSign((W - 50) >> 1, 32, true, v.limVal, true);
}

// 12/19 British theme (no route): the Palace of Westminster standing on the divider, the whole width, drawn before the car (it drives in
// front). Left out with the song in the middle (its text would sit on the building)
// 12/19: a theme's background across the line (bottom row on the divider), dimmed by half when the middle is cleared (비우기: a warning may
// sit there), left out with the song in the middle (its text would sit on it)
void themeBack(const View &v, const unsigned short *px, const unsigned char *al, int w, int h) {
  if (v.songMid || v.np)
    return;
  const int y0 = 87 - h;
  for (int j = 0; j < h; j++)
    for (int i = 0; i < w; i++) {
      int k = j * w + i;
      u32 a = (al[k >> 2] >> (6 - 2 * (k & 3))) & 3;
      int py = y0 + j;
      if (a && i >= g_clipL && i < g_clipR && py >= 0) {
        u16 c = px[k];
        if (v.center)
          c = (u16)(0x8000u | ((c & 0x7BDEu) >> 1));
        g_px[py * W + i] = mix(g_px[py * W + i], c, a);
      }
    }
}
void ukBack(const View &v) { themeBack(v, kWvSkyPx, kWvSkyA, kWvSkyW, kWvSkyH); }        // British: Westminster
void townBack(const View &v) { themeBack(v, kWvTownPx, kWvTownA, kWvTownW, kWvTownH); }  // winter: the snowy town
// 12/20 계절 테마(theme 3..8): 봄 도쿄·한옥 / 여름 해변·뉴욕 / 가을 은행나무·시골 — 바탕(영국처럼) + 움직임(seasonAnim)
void seasonBack(const View &v) {
  switch (v.theme) {
    case 3: themeBack(v, kWvSeason0Px, kWvSeason0A, kWvSeason0W, kWvSeason0H); break;
    case 4: themeBack(v, kWvSeason1Px, kWvSeason1A, kWvSeason1W, kWvSeason1H); break;
    case 5: themeBack(v, kWvSeason2Px, kWvSeason2A, kWvSeason2W, kWvSeason2H); break;
    case 6: themeBack(v, kWvSeason3Px, kWvSeason3A, kWvSeason3W, kWvSeason3H); break;
    case 7: themeBack(v, kWvSeason4Px, kWvSeason4A, kWvSeason4W, kWvSeason4H); break;
    case 8: themeBack(v, kWvSeason5Px, kWvSeason5A, kWvSeason5W, kWvSeason5H); break;
    default: break;
  }
}
// 테마 파일 값: 한 글자 '0'..'8' 또는 낱말(winter, uk, tokyo, hanok, beach, nyc, ginkgo, country) -> 0..8
inline u8 themeOf(const char *t) {
  static const char *const kWords[9] = {"", "winter", "uk", "tokyo", "hanok", "beach", "nyc", "ginkgo", "country"};
  if (t[0] >= '0' && t[0] <= '8' && (!t[1] || t[1] == '\n' || t[1] == '\r' || t[1] == ' '))
    return (u8)(t[0] - '0');
  for (int k = 1; k < 9; k++) {
    const char *a = t, *b = kWords[k];
    while (*b && *a == *b) { a++; b++; }
    if (!*b && (!*a || *a == '\n' || *a == '\r' || *a == ' '))
      return (u8)k;
  }
  return 0;
}
// 12/20 계절 테마 움직임(경로 없을 때, 차 위로 구분선 위 전체): 봄 = 꽃잎이 바람에 날림, 여름 해변 = 갈매기 두 마리, 여름 뉴욕 = 비,
// 가을 = 낙엽이 흔들리며 떨어짐. 눈(winter)과 같은 방식: 입자마다 해시로 자리·속도, 시계는 v.snowMs, 고정 나눗셈만.
inline u32 seasonHash(u32 n) {
  u32 h = (n + 1u) * 0x9E3779B9u;
  h ^= h >> 15, h *= 0x2C1B3C6Du, h ^= h >> 12, h *= 0x297A2D39u, h ^= h >> 15;
  return h;
}
inline void seasonDot(int x, int y, u16 c) {
  if (x >= g_clipL && x < g_clipR && x >= 0 && x < W && y >= 0 && y < 87)
    g_px[y * W + x] = c;
}
// 12/24 (사용자 '좀 더 크게'): 꽃잎·낙엽 모양을 기준점(g_sAx, g_sAy) 둘레로 두 배 — 한 점이 2x2
int g_sAx, g_sAy;
inline void seasonBig(int x, int y, u16 c) {
  const int X = g_sAx + ((x - g_sAx) << 1), Y = g_sAy + ((y - g_sAy) << 1);
  seasonDot(X, Y, c), seasonDot(X + 1, Y, c), seasonDot(X, Y + 1, c), seasonDot(X + 1, Y + 1, c);
}
void seasonAnim(const View &v) {
  const u32 t = v.snowMs >> 6;  // 1/16 s
  if (v.theme == 3 || v.theme == 4) {  // 봄: 벚꽃잎 18장(두 배 크기), 아래로 천천히 + 왼쪽으로 바람
    // 12/24 (사용자 '벚꽃이 잘 안 보임'): 2점 → 다섯 점 꽃잎 + 진분홍 테두리 + 흰 가운데(분홍 벚나무 바탕 위에서도 보이게), 뒤집히며 세 모양
    const u16 pk = rgb(255, 190, 214), hi = rgb(255, 244, 248), rim = rgb(196, 62, 120);
    for (u32 n = 0; n < 18; n++) {
      u32 h = seasonHash(n);
      u32 sp = 2u + ((h >> 3) & 3u);                                   // 아래 2..5 px/s
      u32 wd = 3u + ((h >> 7) & 3u);                                   // 왼쪽 3..6 px/s
      int y = (int)(((t * sp >> 4) + ((h >> 16) & 127u)) % 86u);
      int x = (int)((((h >> 16) * 248u) >> 16) + 600u - ((t * wd >> 4) % 248u)) % 248;
      int sw = (int)(((t >> 2) + n) & 7u);
      y += sw < 2 ? 0 : sw < 4 ? 1 : sw < 6 ? 0 : -1;                  // 살랑
      g_sAx = x, g_sAy = y;
      switch (((t >> 3) + n) % 3u) {                                   // 뒤집히며 모양이 바뀜
        case 0:  // 둥근 꽃잎(가로)
          seasonBig(x - 1, y, rim), seasonBig(x, y, pk), seasonBig(x + 1, y, pk), seasonBig(x + 2, y, rim);
          seasonBig(x, y - 1, rim), seasonBig(x + 1, y - 1, pk), seasonBig(x, y + 1, pk), seasonBig(x + 1, y + 1, rim);
          seasonBig(x + 1, y, hi);
          break;
        case 1:  // 세운 꽃잎
          seasonBig(x, y - 1, rim), seasonBig(x, y, pk), seasonBig(x, y + 1, pk), seasonBig(x, y + 2, rim);
          seasonBig(x - 1, y, pk), seasonBig(x + 1, y + 1, pk), seasonBig(x - 1, y + 1, rim), seasonBig(x + 1, y, rim);
          seasonBig(x, y, hi);
          break;
        default:  // 옆으로 선 꽃잎(얇게)
          seasonBig(x - 1, y + 1, rim), seasonBig(x, y, pk), seasonBig(x + 1, y, hi), seasonBig(x + 2, y - 1, rim);
          seasonBig(x, y + 1, pk), seasonBig(x + 1, y - 1, pk);
          break;
      }
    }
  } else if (v.theme == 5) {  // 여름 해변: 갈매기 두 마리가 위쪽을 천천히 가로지름, 날갯짓
    const u16 wh = rgb(235, 238, 242);
    for (u32 n = 0; n < 2; n++) {
      int x = (int)(((t * (5u + n * 2u) >> 4) + n * 131u) % 300u) - 26;  // 오른쪽으로 5·7 px/s, 화면 밖에서 들어옴
      int y = 14 + (int)n * 9 + (int)(((t >> 4) + n) & 1u);
      const bool up = ((t >> 2) + n) & 1u;
      seasonDot(x, y, wh);                                             // 몸
      seasonDot(x - 1, up ? y - 1 : y, wh), seasonDot(x - 2, up ? y - 2 : y, wh);
      seasonDot(x + 1, up ? y - 1 : y, wh), seasonDot(x + 2, up ? y - 2 : y, wh);
    }
  } else if (v.theme == 6) {  // 여름 뉴욕: 비 36줄기, 빠르게 약간 비스듬히
    const u16 rn = rgb(150, 172, 205);
    for (u32 n = 0; n < 36; n++) {
      u32 h = seasonHash(n + 100u);
      u32 sp = 40u + ((h >> 3) & 15u);                                 // 40..55 px/s
      int y = (int)(((t * sp >> 4) + ((h >> 16) & 127u)) % 92u) - 4;
      int x = (int)((((h >> 16) * 248u) >> 16) + 400u - ((t * sp >> 6) % 248u)) % 248;
      seasonDot(x, y, rn), seasonDot(x, y + 1, rn), seasonDot(x - 1, y + 2, rn);
    }
  } else if (v.theme == 7 || v.theme == 8) {  // 가을: 낙엽 13장(두 배 크기), 흔들리며 떨어지고 빙글 돌아 모양이 바뀜
    // 12/24 (사용자 '단풍·은행잎이 잘 안 보임'): 2~3점 → 은행잎(5칸 부채+잎자루)·단풍잎(다섯 갈래 별) 5x5 크기, 그늘·잎자루는 반 밝기(검은 하늘=HUD 투명 위에서도 모양이 남게)
    const u16 cols[3] = {rgb(255, 214, 40), rgb(255, 128, 24), rgb(230, 40, 28)};  // 은행 노랑, 주황 단풍, 빨간 단풍
    for (u32 n = 0; n < 13; n++) {
      u32 h = seasonHash(n + 200u);
      const u32 kind = (h >> 5) % 3u;
      u16 c = cols[kind], d = (u16)(0x8000u | ((c & 0x7BDEu) >> 1));    // 그늘·잎자루: 반 밝기(검은 하늘에서도 보이게)
      u32 sp = 3u + ((h >> 3) & 3u);                                   // 아래 3..6 px/s
      int y = (int)(((t * sp >> 4) + ((h >> 16) & 127u)) % 86u);
      int x = (int)(((h >> 16) * 248u) >> 16);
      int sw = (int)(((t >> 2) + n * 3u) & 15u);                       // 좌우로 크게 흔들림 -4..4
      x += sw < 4 ? sw : sw < 12 ? 8 - sw : sw - 16;
      g_sAx = x, g_sAy = y;
      const u32 turn = ((t >> 2) + n) & 3u;                            // 빙글: 네 모양
      if (kind == 0) {  // 은행잎: 5칸 부채 + 가운데 갈라짐 + 잎자루
        if (turn == 0 || turn == 2) {
          const int dy = turn == 0 ? 1 : -1;                           // 부채가 위 / 아래
          seasonBig(x - 2, y - dy, c), seasonBig(x - 1, y - dy, c), seasonBig(x + 1, y - dy, c), seasonBig(x + 2, y - dy, c);
          for (int i = -2; i <= 2; i++) seasonBig(x + i, y, c);
          seasonBig(x - 1, y + dy, d), seasonBig(x, y + dy, c), seasonBig(x + 1, y + dy, d);
          seasonBig(x, y + 2 * dy, d);                                 // 잎자루
        } else {
          const int dx = turn == 1 ? 1 : -1;                           // 옆으로 누운 부채
          seasonBig(x - dx, y - 2, c), seasonBig(x - dx, y - 1, c), seasonBig(x - dx, y + 1, c), seasonBig(x - dx, y + 2, c);
          for (int i = -2; i <= 2; i++) seasonBig(x, y + i, c);
          seasonBig(x + dx, y - 1, d), seasonBig(x + dx, y, c), seasonBig(x + dx, y + 1, d);
          seasonBig(x + 2 * dx, y, d);
        }
      } else {  // 단풍잎: 다섯 갈래 별(5x5) + 잎자루
        const bool tilt = turn & 1u;
        for (int i = -1; i <= 1; i++) seasonBig(x + i, y, c), seasonBig(x + i, y - 1, i ? d : c);
        seasonBig(x, y + 1, c);
        if (!tilt) {
          seasonBig(x, y - 2, c), seasonBig(x - 2, y - 2, c), seasonBig(x + 2, y - 2, c);   // 위 세 갈래
          seasonBig(x - 2, y, c), seasonBig(x + 2, y, c);                                  // 양옆 갈래
          seasonBig(x - 1, y + 1, d), seasonBig(x + 1, y + 1, d), seasonBig(x, y + 2, d);  // 아래 + 잎자루
        } else {
          seasonBig(x + 1, y - 2, c), seasonBig(x - 1, y - 2, c), seasonBig(x + 2, y - 1, c), seasonBig(x - 2, y + 1, c);
          seasonBig(x + 2, y + 1, c), seasonBig(x - 1, y + 2, d), seasonBig(x + 1, y + 2, d);
        }
      }
    }
  }
}
// 12/19 winter theme (no route): the snowy town behind the car (townBack, drawn first), its snowman in front of the car, snow falling
// above the line. 28 flakes, each its own
// column, speed and sway; the clock comes from the glue (v.snowMs). Constant divisors only (no variable division on the target).
void snowFall(const View &v, u32 count);
void winter(const View &v) {
  const int sx = kWvSnowX, sy = 88 - kWvSnowH;  // the town's own snowman, on the divider where the illustration has him
  for (int j = 0; j < (v.songMid || v.np ? 0 : kWvSnowH); j++)  // no snowman with the song in the middle (always, or its 5 s)
    for (int i = 0; i < kWvSnowW; i++) {
      int k = j * kWvSnowW + i;
      u32 a = (kWvSnowA[k >> 2] >> (6 - 2 * (k & 3))) & 3;
      int px = sx + i, py = sy + j;
      if (a && px >= g_clipL && px < g_clipR && py >= 0 && py < 87)
        g_px[py * W + px] = mix(g_px[py * W + px], kWvSnowPx[k], a);
    }
  snowFall(v, 28);
}
// 눈 내리기(겨울 두 테마 공용): n 송이. 12/20 웨스트민스터에도(조금 적게)
void snowFall(const View &v, u32 count) {
  const u16 flake = rgb(255, 255, 255), soft = rgb(170, 175, 185);
  const u32 t = v.snowMs >> 6;  // 1/16 s
  for (u32 n = 0; n < count; n++) {
    u32 h = (n + 1u) * 0x9E3779B9u;  // a mixed hash per flake (its column, speed, start and size)
    h ^= h >> 15, h *= 0x2C1B3C6Du, h ^= h >> 12, h *= 0x297A2D39u, h ^= h >> 15;
    int x = (int)(((h >> 16) * 248u) >> 16);
    u32 sp = 3u + ((h >> 3) & 3u);                                        // 3..6 px per 16 ticks (~3..6 px/s)
    int y = (int)(((t * sp >> 4) + ((h >> 16) & 127u)) % 86u);
    int sw = (int)(((t >> 3) + n) & 7u);                                   // a slow sway: 0 1 2 1 0 -1 -2 -1
    x += sw < 3 ? sw : sw < 6 ? 4 - sw : sw - 8;
    if (x < 0 || x >= W)
      continue;
    // 12/24 (사용자 '눈도 좀 키워'): 1점 → 2x2 송이, 넷 중 하나는 3x3 십자 + 흐린 모서리, 여덟 중 하나는 5칸 별 모양 결정
    const u32 sz = (h >> 9) & 7u;
    if (sz == 0) {  // 큰 결정: 가운데 2x2 + 위아래·좌우로 한 칸씩 + 대각 흐린 점
      for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) seasonDot(x + i, y + j, flake);
      seasonDot(x, y - 1, flake), seasonDot(x + 1, y - 1, soft), seasonDot(x, y + 2, soft), seasonDot(x + 1, y + 2, flake);
      seasonDot(x - 1, y, flake), seasonDot(x - 1, y + 1, soft), seasonDot(x + 2, y, soft), seasonDot(x + 2, y + 1, flake);
      seasonDot(x - 1, y - 1, soft), seasonDot(x + 2, y + 2, soft), seasonDot(x + 2, y - 1, soft), seasonDot(x - 1, y + 2, soft);
    } else if (sz <= 2) {  // 중간: 3x3 십자 + 흐린 모서리
      seasonDot(x, y, flake), seasonDot(x - 1, y, flake), seasonDot(x + 1, y, flake), seasonDot(x, y - 1, flake), seasonDot(x, y + 1, flake);
      seasonDot(x - 1, y - 1, soft), seasonDot(x + 1, y + 1, soft), seasonDot(x + 1, y - 1, soft), seasonDot(x - 1, y + 1, soft);
    } else {  // 작은 송이: 2x2(아래 줄은 흐리게)
      seasonDot(x, y, flake), seasonDot(x + 1, y, flake), seasonDot(x, y + 1, soft), seasonDot(x + 1, y + 1, flake);
    }
  }
}
// the line at the top when nothing warns (12/19): wideview_tag picks it. The red word is MINI's Chili Red (the gear M's red).
void makerLine(const View &v) {
  const WvFont *f = font(false, 14);
  const u16 white = cWhite(), chili = rgb(226, 23, 31);
  if (v.tag == 3)
    return;
  if (v.tag == 0) {
    text(f, W / 2, 22, "Made by. Musthav", rgb(65, 105, 225), 1);  // royal blue (#4169E1)
    return;
  }
  const char *a = v.tag == 1 ? "MINI. " : "MINI. BIG ", *b = v.tag == 1 ? "NOT" : "LOVE", *c = v.tag == 1 ? " NORMAL" : "";
  int x = W / 2 - ((textW(f, a) + textW(f, b) + textW(f, c)) >> 1);
  x = text(f, x, 22, a, white);
  x = text(f, x, 22, b, chili);
  text(f, x, 22, c, white);
}

void drawFree(const View &v) {
  clear();
  if (v.theme >= 3)  // 12/20 계절 테마: 바탕 먼저(영국과 같음)
    seasonBack(v);
  else if (v.theme == 2)  // 12/19 British: Westminster first, so the warnings, the top line and the car all go over it
    ukBack(v);
  else if (v.theme == 1)  // 12/19 winter: the snowy town first, the same way (the snowman comes after the car, in winter())
    townBack(v);
  const u16 white = cWhite();
  if (v.center) {  // the middle cleared: the maker's line stays on top, a warning centred in the space under it
    makerLine(v);
    centerWarn(v);
  } else if (v.cam || v.sec || v.lim) {  // 1.0.32 (the user 12/25): larger over the car: the 36 px sign, 26 px distance / 24 px average
    u32 lim = v.cam ? v.camLimit : v.sec ? v.secLimit : v.limVal;
    bool over = v.cam ? v.camOver : v.sec ? v.secOver : true;
    signSized(4, 2, 36, kWv_DISC_S, kWv_FACE_S, 15, 14, lim, over);
    if (v.cam) {
      // 1.1.6: "통과중" in place of the distance; the screen's kind after it (the row has room to the right)
      int e = v.camPass ? text(font(false, 16), 48, 28, kPassWord, over ? cRed() : white)
                        : dist(48, 31, v.camNum, v.camUnit, 26, 15, over ? cRed() : white);
      if (v.camKind)
        text(font(false, 16), e + 10, 28, camKindWord(v.camKind), white);
    } else if (v.sec) {
      const u16 c = over ? cRed() : white;
      const WvFont *t12 = font(false, 12);
      char t[8];
      utoa(t, sizeof t, v.secAvg);
      int e = text(t12, 48, 21, "\xea\xb5\xac\xea\xb0\x84 \xed\x8f\x89\xea\xb7\xa0", white) + 5;  // 구간 평균
      e = text(font(true, 24), e, 21, t, c) + 2;
      text(t12, e, 21, "km/h", c);
      const int bx0 = 48, bx1 = v.gear ? kEtaCx - 30 : W - 4;  // the remaining section: a bar to the right edge (to the gear)
      rect(bx0, 27, bx1, 32, cBarBg());
      if (v.secFrac)
        rect(bx0, 27, bx0 + (int)udiv((int)v.secFrac * (bx1 - bx0), 96), 32, c);
      if (!v.gear) {  // 남은 1.8km at the right (with the gear there is no room)
        int w = textW(t12, "\xeb\x82\xa8\xec\x9d\x80 ") + textW(t12, v.secNum) + 1 + textW(t12, v.secUnit);
        int rx = text(t12, bx1 - w, 21, "\xeb\x82\xa8\xec\x9d\x80 ", white);
        rx = text(t12, rx, 21, v.secNum, white) + 1;
        text(t12, rx, 21, v.secUnit, white);
      }
    }
  } else {  // nothing to warn about: the maker's line, centred at the top (also with the middle cleared)
    makerLine(v);  // centred at the top: the menu's choice (Made by. Musthav in royal blue, MINI. NOT NORMAL, MINI. BIG LOVE, or nothing)
  }
  const int npR = v.gear ? kEtaCx - 30 : W - 4;  // beta.35: the song's text stops before the gear
  if (v.np) {  // no car: the song playing now, sized to the space above the divider
    if (v.npArt)
      for (int y = 0; y < 48; y++)
        for (int x = 0; x < 48; x++) {
          const u8 *p = v.npRgb + (y * 48 + x) * 3;
          g_px[(35 + y) * W + 6 + x] = rgb(p[0], p[1], p[2]);
        }
    else
      mask(kWv_PLAYER_L, 6 + ((48 - maskW(kWv_PLAYER_L)) >> 1), 35, white);  // the music player, as in the song row
    char t[200];
    if (v.npArtist[0]) {
      const WvFont *f = font(false, 14);
      if (textW(f, v.npArtist) <= npR - 62)
        text(f, 62, 54, v.npArtist, rgb(170, 175, 182));
      else {
        fitCut(v.npArtist, f, 14, npR - 62, t, sizeof t);
        text(f, 62, 54, t, rgb(170, 175, 182));
      }
    }
    u32 sz = fitSong(v.npTitle, npR - 62, t, sizeof t);  // 16 / 14 / 12 px, then an ellipsis
    text(font(false, sz), 62, v.npArtist[0] ? 77 : 66, t, white);
  }
  if (v.car >= 1 && v.car <= 5) {  // the car, centred (or driving across), its wheels on the divider; clipped at the edges
    int x = v.carMove ? v.carX : (W - carW(v.car, v.carPaint)) >> 1;
    if (carPainted(v.car, v.carPaint))  // beta.19: in its paint
      carPic(kWvCarPics[v.car - 1], v.carPaint - 1, x, 87 - kWvCarPics[v.car - 1].h);
    else
      mask(carMask(v.car), x, 87 - kWvMasks[carMask(v.car)].h, white);
  }
  if (v.theme == 1)  // 12/19 winter: the snowman in front of the car (it drives behind him), then the snow over everything above the line
    winter(v);
  else if (v.theme == 2)  // 12/20 겨울 - 웨스트민스터: 눈(눈사람 없이, 조금 적게)
    snowFall(v, 20);
  else if (v.theme >= 3)  // 12/20 계절 움직임(꽃잎·갈매기·비·낙엽), 차 위로
    seasonAnim(v);
  gearBox(v, kEtaCx - 25, 8);  // beta.35: the gear at the top right, over the car
  rect(0, 87, W - 1, 88, v.tacho || v.sport ? cRed() : v.eco ? cGreen() : white);  // the divider, always (Sport red, Green green)
  if (v.clim) {  // the climate changed: its row for 4 s
    climateRow(v);
    return;
  }
  if (v.song[0]) {  // a new song: its row for 5 s (also in Sport mode)
    songRow(v);
    return;
  }
  if (v.tacho) {  // Sport mode: the rev counter
    tachoRow(v);
    return;
  }
  int right = 244;
  if (v.drive[0]) {  // the driving time, right-aligned
    int w = textW(font(true, 14), v.drive);
    text(font(true, 14), right - w, 111, v.drive, white);
    right -= w + 10;
  }
  if (v.road[0]) {
    char t[180];
    u32 sz = fitSong(v.road, right - (kRowX + 2), t, sizeof t);  // 16 / 14 / 12 px, then an ellipsis
    text(font(false, sz), kRowX + 2, 111, t, white);
  }
}

// ---- C05 (2.0.0-beta.9 c05code.h rle16, unchanged)
unsigned rle16(unsigned w, unsigned h, const unsigned short *px, unsigned char *out, unsigned cap) {
  if (w % 4 || w > 800 || h > 480 || cap < 8)
    return 0;
  u16 row[800];
  u32 n = 4;
  out[0] = (u8)(w >> 8), out[1] = (u8)w, out[2] = (u8)(h >> 8), out[3] = (u8)h;
  for (u32 j = 0; j < h; j++) {
    for (u32 i = 0; i < w; i++)
      row[i] = px[j * w + (i ^ 1)];
    u32 i = 0;
    while (i < w) {
      u32 k = 1;
      while (i + k < w && row[i + k] == row[i] && k < 128)
        k++;
      if (k >= 2) {
        if (n + 3 > cap)
          return 0;
        out[n++] = (u8)(0x80 | (k - 1));
        out[n++] = (u8)(row[i] >> 8);
        out[n++] = (u8)row[i];
        i += k;
        continue;
      }
      k = 1;
      while (i + k < w && k < 128 && (i + k + 1 >= w || row[i + k] != row[i + k + 1]))
        k++;
      if (n + 1 + 2 * k > cap)
        return 0;
      out[n++] = (u8)(k - 1);
      for (u32 q = 0; q < k; q++) {
        out[n++] = (u8)(row[i + q] >> 8);
        out[n++] = (u8)row[i + q];
      }
      i += k;
    }
  }
  while ((n - 4) % 4) {
    if (n >= cap)
      return 0;
    out[n++] = 0;
  }
  for (u32 p = 4; p < n; p += 4) {
    u8 a = out[p], b = out[p + 1];
    out[p] = out[p + 3];
    out[p + 1] = out[p + 2];
    out[p + 2] = b;
    out[p + 3] = a;
  }
  return n;
}

// ---- 1.0.11: the shift gauge (the user 12/21, after the iDrive gauge ShiftDeck): flat colours only, so the picture codes small (C05's
// run-length) and goes out fast. Layout in 248 x 116 (the HUD's own speed stays left of it):
//   y 1..12   12 shift lamps (6 white, 3 yellow, 3 red), lit over the last 2000 rpm before the shift revs; at the shift all red, flashing
//   y 18..70  the revs, 44 px digits, "RPM" under them; at the right the gear (P R N in their colours, D / S / M with the engaged gear)
//   y 88..105 the sweep bar 0..7000 in 28 segments (light blue, blue, orange, red) and the shift revs' marker; 0..7 under it
namespace {
inline u16 cSvDim() { return rgb(38, 38, 42); }
}
template <int HH>
void svPara(int x0, int x1, int y0, int sk, u16 c) {  // a parallelogram leaning right, HH rows (a constant: no division by a variable)
  for (int y = 0; y < HH; y++) {
    int dx = sk - (y * sk + HH / 2) / HH;
    rect(x0 + dx, y0 + y, x1 + dx, y0 + y, c);
  }
}
void drawShift(const View &v) {
  clear();
  const u16 white = cWhite(), red = cRed();
  // the lamps
  for (int i = 0; i < 12; i++) {
    int a = 6 + i * 20, b = a + 15;
    u16 on = i < 6 ? white : i < 9 ? rgb(255, 190, 30) : red;
    bool lit = !v.svNone && (v.svShift ? !v.svFlashOff : (u32)i < v.svLamps);
    svPara<11>(a, b, 1, 3, lit ? (v.svShift ? red : on) : cSvDim());
  }
  // the revs
  char n[8];
  if (v.svNone)
    scopy(n, sizeof n, "----");
  else
    utoa(n, sizeof n, v.svRpm * 10u);
  text(font(true, 44), 96, 66, n, v.svShift ? red : white, 1);
  text(font(false, 10), 96, 80, "RPM", rgb(150, 155, 162), 1);
  // the gear: the same box as the HUD's gear (gearBox), always up; D / S / M with the engaged gear's number (1.0.12, the user 12/21)
  gearBox(v, 194, 14);
  if (v.mode >= 1 && v.mode <= 3) {  // the driving mode's word beside the gear box (the user 12/21), in its colour, the divider's script
    const int id = kWv_MODE_MID + v.mode - 1;
    const WvMask &m = kWvMasks[id];
    mask(id, 189 - (m.bx + (int)m.w), 84, v.mode == 3 ? red : v.mode == 2 ? cGreen() : white);
  }
  // the bar
  const int X0 = kRowX + 2, X1 = 244, Y0 = 92, SK = 3;  // from kRowX: the HUD's own speed and km/h cover x 0..30 down here
  static const int BH = 13;
  for (u32 i = 0; i < kSvBarN; i++) {
    u32 top = (i + 1) * 250u;  // the segment's upper end, rpm
    u16 on, off;
    if (top <= 3000)
      on = rgb(94, 200, 240), off = rgb(23, 54, 68);
    else if (top <= 5000)
      on = rgb(47, 111, 214), off = rgb(19, 37, 74);
    else if (top <= 6000)
      on = rgb(242, 106, 46), off = rgb(74, 34, 20);
    else
      on = rgb(235, 35, 35), off = rgb(74, 18, 18);
    int a = X0 + (int)(i * (u32)(X1 - X0) / kSvBarN), b = X0 + (int)((i + 1) * (u32)(X1 - X0) / kSvBarN) - 2;
    bool lit = !v.svNone && i < v.svBar;
    svPara<BH>(a, b, Y0, SK, lit ? on : off);  // 1.0.12: no white at the shift (the lamps above flash)
  }
  if (v.svTarget) {  // the shift revs' marker: a red triangle over the bar
    int x = X0 + (int)(v.svTarget * (u32)(X1 - X0) / 70u);
    for (int k = 0; k < 4; k++)
      rect(x - 3 + k, 86 + k, x + 3 - k, 86 + k, red);
  }
  const WvFont *t9 = font(false, 9);
  for (u32 k = 0; k <= 7; k++) {
    char d[2] = { (char)('0' + k), 0 };
    int x = X0 + (int)(k * (u32)(X1 - X0) / 7u);
    text(t9, x, 115, d, k >= 6 ? red : rgb(200, 204, 210), k == 0 ? 0 : k == 7 ? 2 : 1);
  }
}
}  // namespace wv
#ifndef WV_CORE_ONLY  // the 1.6.x glue (hud.h): MOST calls, options, ADAS; the 2.0 build (v2/rgwide.cpp) takes the renderer only

// ---- the hooks into hud.h's worker
char g_wideRoad[96];   // the maneuver's own road / description, kept before composeStreet adds its prefixes (worker)
bool g_wideShown;      // our junction view is up (frame 3 shown)
u32 g_wideHash, g_wideCount, g_wideSecMax;
bool g_wideFailLogged;
u32 g_wideToggleMs;
u16 g_wideVis = 0x13;  // the pair's shown half
wv::View g_wideLast;   // the last picture's state (the simulator draws its blink phases from it)
// the car menu's Wide View switches (HUD 화면), read again every 50th picture round (a few seconds): no restart
struct WideOpts {
  u8 car;      // wideview_car: 1..5 f56 f55 f57 f54 f60, 0 none
  bool move;   // hud_car_move_off: off
  bool art;    // hud_art_off: off
  bool blink;  // hud_blink_off: off
  bool next;   // beta.65: hud_next_off: off (EntryNav2's menu 경로 안내중 › 하단 표시 › 다음 턴, as NBT Evo's beta.64)
  u8 mid;      // no car: 0 the song always (no file), 1 the song on a change ("chg"), 2 nothing ("nil")
  u8 tag;      // wideview_tag: 0 Made by. Musthav (no file), 1 "nn" MINI. NOT NORMAL, 2 "love" MINI. BIG LOVE, 3 "off" nothing
  u8 theme;    // wideview_theme: 0 plain (no file), 1 "winter"
};
WideOpts g_wideOpts;
u32 g_wideOptTick;  // 0: read at the next round
const WideOpts &wideOpts() {
  if (g_wideOptTick++ % 50 == 0) {
    char w[8];
    readWord("wideview_car", w, sizeof w);
    static const char *const names[5] = { "f56", "f55", "f57", "f54", "f60" };
    g_wideOpts.car = 0;
    g_wideOpts.mid = w[0] == 'c' && w[1] == 'h' && w[2] == 'g' ? 1 : w[0] == 'n' && w[1] == 'i' && w[2] == 'l' ? 2 : 0;
    for (u32 i = 0; i < 5; i++)
      if (w[0] == names[i][0] && w[1] == names[i][1] && w[2] == names[i][2] && !w[3])
        g_wideOpts.car = (u8)(i + 1);
    {
      char t[8];
      readWord("wideview_tag", t, sizeof t);
      g_wideOpts.tag = (t[0] == '1' && !t[1]) || (t[0] == 'n' && t[1] == 'n' && !t[2]) ? 1  // the car menu writes "0".."3"
                     : (t[0] == '2' && !t[1]) || (t[0] == 'l' && t[1] == 'o' && t[2] == 'v' && t[3] == 'e' && !t[4]) ? 2
                     : (t[0] == '3' && !t[1]) || (t[0] == 'o' && t[1] == 'f' && t[2] == 'f' && !t[3]) ? 3 : 0;
    }
    {
      char t[12];  // 12/20: 7글자 낱말(country)도
      readWord("wideview_theme", t, sizeof t);
      g_wideOpts.theme = wv::themeOf(t);
    }
    g_wideOpts.move = !readSwitch("hud_car_move_off", 0, 0);
    g_wideOpts.art = !readSwitch("hud_art_off", 0, 0);
    g_wideOpts.blink = !readSwitch("hud_blink_off", 0, 0);
    g_wideOpts.next = !readSwitch("hud_next_off", 0, 0);
  }
  return g_wideOpts;
}
// the song (hud_offnavi: rghook.c reads iAP2 NowPlayingUpdate, hud.h's g_song hands it over; the car menu's song option)
extern int (*g_song)(char *, char *, unsigned, unsigned *);
extern bool g_optSong;
extern int (*g_art)(unsigned char *, unsigned, unsigned *);  // album art (rghook.c rg_art): -most only, else 0
const u32 kWideSongMs = 5000;
// a bracket part is featuring when it starts with feat / ft. / featuring / with (any case)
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
// brackets out ("(DayTime Version)", "(방탄소년단)"), but featuring kept as " (feat. ...)"; spaces tidied
void wideTidy(const char *in, char *o, u32 cap) {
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
// "가수 - 제목" for 5 s after the song changes (not for the first song of the session), else 0
const char *wideSong(u32 *songSeq) {
  static u32 seen, until;
  static bool init;
  static char line[200];
  if (!g_song)
    return 0;
  char t[128], a[128];
  unsigned seq = 0;
  int known = g_song(t, a, sizeof t, &seq);
  if (!init || !g_optSong) {
    init = true;
    seen = seq;
    until = 0;
    return 0;
  }
  if (known && seq != seen) {
    seen = seq;
    char tt[128], aa[128];
    wideTidy(t, tt, sizeof tt);
    wideTidy(a, aa, sizeof aa);
    wv::scopy(line, sizeof line, aa);
    if (aa[0] && tt[0])
      wv::scat(line, sizeof line, " - ");
    wv::scat(line, sizeof line, tt);
    until = nowMs() + kWideSongMs;
    if (!until)
      until = 1;
    if (g_log) {
      char m[240];
      snprintf(m, sizeof m, "CarPlayMenu: HUD: wide view: song for 5 s: %s", line);
      g_log(m);
    }
  }
  if (!until)
    return 0;
  if ((int)(nowMs() - until) >= 0) {
    until = 0;
    return 0;
  }
  *songSeq = seen;
  return line[0] ? line : 0;
}

// force: also when this process never showed it (drawClear: a route's end, the probe's left-over clear after mm-ipod ended)
void wideClear(bool force) {  // the cluster's own frame back (beta.9's kHvRestore)
  if (!g_wideShown && !force)
    return;
  bool was = g_wideShown;
  callH(kRemoveAll, wv::kHandle);
  callH(kRemoveAll, wv::kHandle2);
  g_wideVis = wv::kHandle;
  callHB(kSetVisibility, wv::kHandle, 0, true);
  callHB(kSetVisibility, 0x10, 0, true);
  callHB(kSetVisibility, 0x01, 1, true);
  g_wideShown = false;
  g_wideHash = 0;
  if (was && g_log)
    g_log("CarPlayMenu: HUD: wide view: junction view cleared, frame 1 back");
}

u32 wideHashOf(const wv::View &v) {
  const u8 *p = (const u8 *)&v;
  u32 h = 2166136261u;
  for (u32 i = 0; i < sizeof v; i++) {
    if (i >= (u32)((const u8 *)&v.dUnit - p) && i < (u32)((const u8 *)&v.dUnit - p) + sizeof v.dUnit)
      continue;
    h = (h ^ p[i]) * 16777619u;
  }
  h = (h ^ (u32)(v.dUnit ? v.dUnit[0] : 0)) * 16777619u;  // no route: dUnit is null (EntryNav2/Linux faults on it)
  return h ? h : 1;
}

// Draws the guidance of this round as one picture; true = handled (hud.h's own picture is not drawn).
void wideAdas(wv::View &v, bool freeDrive) {  // the camera / section of this round
  AdasView av;
  if (adasView(av)) {
    if (av.secActive) {
      v.sec = true;
      v.secLimit = (u32)av.secLimit;
      v.secAvg = av.secAvg > 0 ? (u32)av.secAvg : 0;
      v.secOver = av.secLimit > 0 && av.secAvg > av.secLimit;
      if (av.secRemain > g_wideSecMax)
        g_wideSecMax = av.secRemain;
      v.secFrac = g_wideSecMax ? (u32)udiv((int)(av.secRemain * 96u), (int)g_wideSecMax) : 0;
      wv::fmtDist(av.secRemain, v.secNum, sizeof v.secNum, &v.secUnit);
    } else {
      g_wideSecMax = 0;
    }
    if (av.camFound && av.camDist && !v.sec) {
      v.cam = true;
      v.camLimit = (u32)av.camLimit;
      v.camOver = av.over != 0;
      wv::fmtDist(av.camDist, v.camNum, sizeof v.camNum, &v.camUnit);  // already in the ADAS view's 50 m steps
    }
    if (freeDrive && !v.cam && !v.sec && av.over && av.curLimit > 0) {  // no route: speeding without a camera
      v.lim = true;
      v.limVal = (u32)av.curLimit;
    }
  }
}
void wideSongFill(wv::View &v) {  // the song line and its album art (5 s after a change)
  u32 songSeq = 0;
  if (const char *song = wideSong(&songSeq)) {
    wv::scopy(v.song, sizeof v.song, song);
    unsigned artSeq = 0;
    v.art = wideOpts().art && g_art && g_art(v.artRgb, 20, &artSeq) && artSeq == songSeq;  // this song's art (else the note)
    if (!v.art)
      for (u32 i = 0; i < sizeof v.artRgb; i++)
        v.artRgb[i] = 0;
  }
}
// one picture into one half of the junction view pair: RemoveAll, then the C05 segments at x = y = 0 (never the full HUD)
bool wideSendPic(const wv::View &v, u16 handle, u32 &n, u32 &segs) {
  wv::draw(v);
  n = wv::rle16(wv::W, wv::H, wv::g_px, wv::g_c05, sizeof wv::g_c05);
  segs = n ? (n + wv::kSeg - 1) / wv::kSeg : 0;
  if (!n || segs > 255) {
    if (!g_wideFailLogged && g_log)
      g_log("CarPlayMenu: HUD: wide view: picture did not fit the C05 buffer, not sent");
    g_wideFailLogged = true;
    return false;
  }
  callH(kRemoveAll, handle);
  static u8 msg[10 + wv::kSeg];
  for (u32 k = 0; k < segs; k++) {
    u32 at = k * wv::kSeg, len = n - at < (u32)wv::kSeg ? n - at : (u32)wv::kSeg;
    msg[0] = (u8)(handle >> 8);
    msg[1] = (u8)handle;
    msg[2] = msg[3] = msg[4] = msg[5] = 0;
    msg[6] = 0x83;
    msg[7] = (u8)(k + 1);
    msg[8] = (u8)segs;
    msg[9] = 0;
    for (u32 i = 0; i < len; i++)
      msg[10 + i] = wv::g_c05[at + i];
    call(0xC05, msg, 10 + len, true);
  }
  return true;
}
// hash, draw, C05, show: one picture into the junction view (unchanged pictures are not sent again)
bool wideSend(const wv::View &v, bool guide, u32 type, u32 dist) {
  u32 h = wideHashOf(v);
  if (guide) {
    g_shown = true;
    g_fresh = false;
  }
  if (h == g_wideHash && g_wideShown) {
    if (v.blink && (int)(nowMs() - g_wideToggleMs) >= 500) {  // the blink: the other half of the pair, every 0.5 s
      u16 o = g_wideVis == wv::kHandle ? (u16)wv::kHandle2 : (u16)wv::kHandle;
      switchVis(g_wideVis, o);
      g_wideVis = o;
      g_wideToggleMs = nowMs();
    }
    return true;
  }
  u32 t0 = nowMs();
  u32 n = 0, segs = 0;
  if (v.blink) {  // white into 0x13, green into 0x14: the worker then only switches between them (one call)
    static wv::View g;  // static: the View is a few KB
    g = v;
    g.green = true;
    if (!wideSendPic(v, wv::kHandle, n, segs) || !wideSendPic(g, wv::kHandle2, n, segs))
      return true;
  } else if (!guide && g_wideShown) {  // no route (the moving car): into the hidden half, then switch to it
    u16 hid = g_wideVis == wv::kHandle ? (u16)wv::kHandle2 : (u16)wv::kHandle;
    if (!wideSendPic(v, hid, n, segs))
      return true;
    switchVis(g_wideVis, hid);
    g_wideVis = hid;
  } else {
    if (!wideSendPic(v, wv::kHandle, n, segs))
      return true;
    if (g_wideVis != wv::kHandle) {  // out of the blink or the moving car: the 0x13 half
      switchVis(wv::kHandle2, wv::kHandle);
      g_wideVis = wv::kHandle;
    }
  }
  g_wideLast = v;
  if (!g_wideShown || ++g_wideCount % 30 == 0) {  // shown with the first picture (and every 30th, as beta.9)
    callHB(kSetVisibility, 0x01, 0, true);
    callHB(kSetVisibility, 0x10, 1, true);
    callHB(kSetVisibility, wv::kHandle, 1, true);
    if (g_wideVis == wv::kHandle)
      switchVis(wv::kHandle2, wv::kHandle);
    else
      switchVis(wv::kHandle, wv::kHandle2);
  }
  bool first = !g_wideShown;
  g_wideShown = true;
  g_wideHash = h;
  u32 took = nowMs() - t0;
  if ((first || verbose()) && g_log) {
    char line[160];
    snprintf(line, sizeof line, guide ? "CarPlayMenu: HUD: wide view picture: %u bytes, %u calls, %u ms (maneuver type %u, %u m)"
                                         : "CarPlayMenu: HUD: wide view picture without a route: %u bytes, %u calls, %u ms (%u %u)", n, segs,
             took, type, dist);
    g_log(line);
  }
  return true;
}
extern bool g_adasOnly, g_optAddr;
// no route: the free-driving picture (instead of hud_offnavi's position screen and its ADAS round)
bool wideFree() {
  adasNewPass();
  static wv::View v;
  for (u32 i = 0; i < sizeof v; i++)
    ((u8 *)&v)[i] = 0;
  v.free = true;
  wideAdas(v, true);
  if (g_optAddr) {  // hud_offnavi's position row: "동 · 도로" (offText) and the driving time (hmText)
    PosTexts t;
    u32 seq = 0;
    if (posSnap(t, seq)) {
      const char *dong = t.n >= 3 ? t.f[2] : "", *road = t.n >= 4 ? t.f[3] : "";
      wv::scopy(v.road, sizeof v.road, dong);
      if (*dong && *road)
        wv::scat(v.road, sizeof v.road, " \xc2\xb7 ");
      wv::scat(v.road, sizeof v.road, road);
    }
    u32 min = (nowMs() - g_driveBase) / 60000u;
    char m[4];
    wv::utoa(v.drive, sizeof v.drive, min / 60u);
    m[0] = ':', m[1] = (char)('0' + min % 60u / 10u), m[2] = (char)('0' + min % 10u), m[3] = 0;
    wv::scat(v.drive, sizeof v.drive, m);
  }
  {  // the car standing on the divider; moving: the menu's Move the car
    const WideOpts &o = wideOpts();
    u8 car = o.car;
    v.car = car;
    v.tag = o.tag;
    v.theme = o.theme;
    v.snowMs = nowMs();
    v.songMid = !o.car && o.mid == 0;
    if (car && o.move) {  // in from the right edge, out at the left one, every 5 minutes; 1.0.9: a step every second (was 2 s)
      u32 span = (u32)(wv::W + wv::maskW(wv::carMask(car)));  // the whole way, both edges included
      u32 t = nowMs() / 1000u % 300u;                       // 300 steps of 1 s = 5 minutes
      v.carMove = true;
      v.carX = wv::W - (int)(t * span / 299u);
    }
  }
  wideSongFill(v);
  const u8 mid = wideOpts().mid;
  if (!v.car && g_song && (mid == 0 || (mid == 1 && v.song[0]))) {  // no car: the song now in its place (always, or for 5 s on a change)
    char t[128], a[128];
    unsigned seq = 0;
    if (g_song(t, a, sizeof t, &seq) && t[0]) {
      v.np = true;
      wideTidy(t, v.npTitle, sizeof v.npTitle);
      wideTidy(a, v.npArtist, sizeof v.npArtist);
      unsigned artSeq = 0;
      v.npArt = wideOpts().art && g_art && g_art(v.npRgb, 48, &artSeq) && artSeq == seq;
      if (!v.npArt)
        for (u32 i = 0; i < sizeof v.npRgb; i++)
          v.npRgb[i] = 0;
      v.song[0] = 0;
      v.art = false;
      for (u32 i = 0; i < sizeof v.artRgb; i++)
        v.artRgb[i] = 0;
    }
  }
  v.center = !v.car && !v.np;  // the middle empty: the camera / section there, larger
  return wideSend(v, false, 0, 0);
}
bool wideRound(const Guide &g) {
  if (g_adasOnly)  // hud_offnavi's no-route ADAS round: the free-driving picture instead of a route picture
    return wideFree();
  adasNewPass();  // the ADAS values once this round
  static wv::View v;
  for (u32 i = 0; i < sizeof v; i++)
    ((u8 *)&v)[i] = 0;
  v.kind = wv::kindOf(g.type, g.angle, g.side);
  v.kind = wv::sceneOf(v.kind, g_wideRoad, 0, g.angle);  // 1.1.27: the junction pictures in the 1.6 glue too (EntryNav2 Wide View)
  if (g.type >= 28 && g.type <= 46)
    v.rbExit = (u8)(g.type - 27);  // roundabout exit 1..19
  u32 m = g.dist;
  {  // the menu's Blink near the turn
    bool on = wideOpts().blink;
    const int plain = wv::plainKind(v.kind);
    bool turn = plain != wv::kStraight && plain != wv::kArrive && g.type != 11;
    v.blink = on && turn && m <= 50;
  }
  if ((m >= 100 && m < 1000) || v.blink)
    m = (m + 5) / 10 * 10;  // 10 m steps (blinking: 50 40 30 20 10, each a picture pair)  // 10 m steps from 100 m to 1 km (a picture takes about a second to send); exact under 100 m
  wv::fmtDist(m, v.dNum, sizeof v.dNum, &v.dUnit);
  if (v.kind == wv::kArrive)
    wv::scopy(v.name, sizeof v.name, "도착");
  else if (!wv::isDistance(g_wideRoad))
    wv::scopy(v.name, sizeof v.name, g_wideRoad);
  if (!g_etaOff)  // the menu's Arrival time and distance
    wv::scopy(v.eta, sizeof v.eta, g.etaS);
  if (!g_etaOff) {  // the iPhone's remaining distance "4.3 km": number and unit
    u32 i = 0;
    while (g.remS[i] && g.remS[i] != ' ' && (g.remS[i] < 'a' || g.remS[i] > 'z'))
      i++;
    wv::scopy(v.remNum, sizeof v.remNum, g.remS, i);
    while (g.remS[i] == ' ')
      i++;
    wv::scopy(v.remUnit, sizeof v.remUnit, g.remS + i);
  }
  v.nl = g.nl <= 8 && !g_lanesOff ? g.nl : 0;  // the menu's Lane guidance
  for (u32 i = 0; i < v.nl; i++) {
    u32 bits = 0;
    for (u32 j = 0; j < g.lanes[i].na && j < 4; j++)
      bits |= wv::laneDir(g.lanes[i].ang[j]);
    // 1.1.29 (the user 12/28, TMAP 직우 lane drawn straight): the highlighted angle (the way to take from the lane) is one of the lane's
    // ways too; TMAP sends it apart from the angles (as the cluster's own lane drawing already counted it)
    if (g.lanes[i].hl != 1000)
      bits |= wv::laneDir(g.lanes[i].hl);
    if (!bits) {
      v.nl = 0;  // a lane without a way: no lane row
      break;
    }
    v.laneBits[i] = (u8)bits;
    v.laneRec[i] = g.lanes[i].status >= 1;
  }
  wideAdas(v, false);
  // 1.0.29: with a section the lanes stay (drawn in the next-turn row)
  if (g.hasNext && wideOpts().next) {  // beta.65: the menu's 다음 턴
    v.next = true;
    v.nKind = wv::kindOf(g.nType, g.nAngle, g.nSide);
    wv::fmtDist(g.nStep, v.nNum, sizeof v.nNum, &v.nUnit);
    if (v.nKind == wv::kArrive)
      wv::scopy(v.nName, sizeof v.nName, "도착");
    else if (!wv::isDistance(g.nRoad))
      wv::scopy(v.nName, sizeof v.nName, g.nRoad);
  }
  wideSongFill(v);
  return wideSend(v, true, g.type, g.dist);
}
#endif  // WV_CORE_ONLY

