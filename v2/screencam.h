/* screencam.h - Wide View 1.0.28: the speed camera warning a navigation app draws on the CarPlay screen, read from one decoded
 * picture (I420, full-range BT.601 as the iPhone sends it). tools/adas/screen_camera.py is the same method in Python.
 *
 * KakaoNavi draws (12/24 capture; TMAP not seen yet) a white disc in a thick red ring (the limit in black digits) with a solid red box below it (the distance, white
 * digits + "m"); in the full screen the box touches the ring. Found anywhere in the picture (the CarPlay dashboard tile too):
 *   1. red mask on the chroma planes (half size): Cr >= 190, Cb <= 135, luma 45..185
 *   2. connected parts of it; a ring = a part whose top w x w is a square with 12..55 % red and a white middle; its box = the rows
 *      below that are at least half red (the same part), or a solid red part just below (a part of its own)
 *   3. digits: dark luma (<= 90) in the ring's middle band, light luma (>= 185) in the box; glyphs split at empty columns, the
 *      short "m" left out by height; each glyph scaled to 12 x 18 and compared with the ten templates (sum of squared differences)
 * Pure: no I/O, no allocation (the caller's work buffer), no division by a variable (the unit's libc has no EABI helpers): the
 * one scaling step uses a 16.16 reciprocal table built with shifts and subtraction.
 */
#ifndef WV_SCREENCAM_H
#define WV_SCREENCAM_H

typedef unsigned char sc_u8;
typedef unsigned short sc_u16;
typedef unsigned int sc_u32;

#define SC_GW 12
#define SC_GH 18
#define SC_MAXW 1280 /* the largest picture: 1280 x 720 */
#define SC_MAXH 720
#define SC_MAXCOMP 512
#define SC_MINPART 12 /* red parts smaller than this (chroma pixels: traffic specks, text) take no slot */
#define SC_MAXWARN 4

struct sc_warn {
  int limit;     /* km/h */
  int dist;      /* metres, -1 = not read */
  int x, y, w;   /* the ring (picture pixels) */
  int err;       /* the worst glyph's distance to its template (0..255*255) */
  int kind;      /* 1.1.6: 0 plain (속도) / not known, 1 이동식 (TMAP's camcorder), 2 박스형, 3 구간, 4 후면, 5 신호 */
  int avg;       /* 1.1.6: a section's average speed the app shows (km/h), -1 = none */
};

/* work memory: the caller gives one of these (about 1.5 MB) */
struct sc_work {
  sc_u16 lab[(SC_MAXW / 2) * (SC_MAXH / 2)];
  sc_u8 red[(SC_MAXW / 2) * (SC_MAXH / 2)];
  sc_u16 stack[(SC_MAXW / 2) * (SC_MAXH / 2)];
  struct { int x0, y0, x1, y1, n, id; } comp[SC_MAXCOMP];  /* the parts big enough to be a ring or a box */
  sc_u8 bin[256 * 128];
  int near;  /* 1.1.29: sc_find saw a warning-sized red ring it could not read (the reader keeps that picture for the log) */
};

/* the templates: mean glyphs 0..9, 12 x 18, 0..255 (v2/screencam_digits.h, made by tools/adas/screen_camera.py --c) */
#include "screencam_digits.h"

/* a / b for small positive numbers without the EABI divide helper */
static unsigned sc_udiv(unsigned a, unsigned b) {
  unsigned q = 0, bit = 1;
  if (!b)
    return 0;
  while (b <= a && !(b & 0x80000000u)) {
    b <<= 1;
    bit <<= 1;
  }
  while (bit) {
    if (a >= b) {
      a -= b;
      q |= bit;
    }
    b >>= 1;
    bit >>= 1;
  }
  return q;
}

/* glyph boxes in a binary image (w x h, row stride w): split at empty columns, kept when at least minh rows tall */
static int sc_glyphs(const sc_u8 *bin, int w, int h, int minh, int box[][4], int maxn) {
  int n = 0, x = 0;
  while (x < w && n < maxn) {
    int any = 0;
    for (int y = 0; y < h; y++)
      if (bin[y * w + x]) {
        any = 1;
        break;
      }
    if (!any) {
      x++;
      continue;
    }
    int x0 = x, y0 = h, y1 = -1;
    for (; x < w; x++) {
      int col = 0;
      for (int y = 0; y < h; y++)
        if (bin[y * w + x]) {
          col = 1;
          if (y < y0)
            y0 = y;
          if (y > y1)
            y1 = y;
        }
      if (!col)
        break;
    }
    if (y1 >= 0 && y1 - y0 + 1 >= minh) {
      box[n][0] = x0;
      box[n][1] = x;
      box[n][2] = y0;
      box[n][3] = y1 + 1;
      n++;
    }
  }
  return n;
}

/* one glyph scaled to 12 x 18 (each cell the share of set pixels in its source rectangle, 0..255) */
static void sc_norm(const sc_u8 *bin, int w, const int *b, sc_u8 *g) {
  int gw = b[1] - b[0], gh = b[3] - b[2];
  for (int cy = 0; cy < SC_GH; cy++) {
    int sy0 = b[2] + (int)sc_udiv((unsigned)(cy * gh), SC_GH), sy1 = b[2] + (int)sc_udiv((unsigned)((cy + 1) * gh + SC_GH - 1), SC_GH);
    for (int cx = 0; cx < SC_GW; cx++) {
      int sx0 = b[0] + (int)sc_udiv((unsigned)(cx * gw), SC_GW), sx1 = b[0] + (int)sc_udiv((unsigned)((cx + 1) * gw + SC_GW - 1), SC_GW);
      unsigned on = 0, all = 0;
      for (int y = sy0; y < sy1; y++)
        for (int x = sx0; x < sx1; x++) {
          on += bin[y * w + x];
          all++;
        }
      g[cy * SC_GW + cx] = (sc_u8)(all ? sc_udiv(on * 255u, all) : 0);
    }
  }
}

/* the closest template: its digit, *err the sum of squared differences divided by 216 (a mean, 0..65025) */
static int sc_digit(const sc_u8 *g, int *err) {
  int best = -1;
  unsigned be = 0xffffffffu;
  for (int t = 0; t < 20; t++) { /* 0..9 KakaoNavi, 10..19 TMAP (1.1.3) */
    const sc_u8 *ref = t < 10 ? sc_digits[t] : sc_digits2[t - 10];
    unsigned e = 0;
    for (int i = 0; i < SC_GW * SC_GH; i++) {
      int v = (int)g[i] - (int)ref[i];
      e += (unsigned)(v * v);
    }
    if (e < be) {
      be = e;
      best = t < 10 ? t : t - 10;
    }
  }
  *err = (int)sc_udiv(be, SC_GW * SC_GH);
  return best;
}

/* read the digits of a binary line; the number, or -1. *err the worst glyph's */
static int sc_number(const sc_u8 *bin, int w, int h, int minh, int *err, int maxd) {
  int box[8][4], n = sc_glyphs(bin, w, h, minh, box, 8), v = 0, tall = 0, m = 0;
  sc_u8 g[SC_GW * SC_GH];
  *err = 0;
  /* 1.1.2: the "m" after the distance is shorter than the digits; at a bigger size it passed minh ("233m" read 2337): keep only
     glyphs at least 80 % of the tallest */
  for (int i = 0; i < n; i++)
    if (box[i][3] - box[i][2] > tall)
      tall = box[i][3] - box[i][2];
  for (int i = 0; i < n; i++)
    if ((box[i][3] - box[i][2]) * 100 >= tall * 80) {
      for (int j = 0; j < 4; j++)
        box[m][j] = box[i][j];
      m++;
    }
  n = m;
  if (n < 1 || n > maxd)
    return -1;
  for (int i = 0; i < n; i++) {
    int e, d;
    sc_norm(bin, w, box[i], g);
    d = sc_digit(g, &e);
    if (e > *err)
      *err = e;
    v = v * 10 + d;
  }
  return v;
}

/* 1.1.3: the distance box in metres ("622m") or, inside a TMAP section, in kilometres with one decimal ("1.6km"): a dot between two
 * digits (set pixels low in the gap, shorter than a third of the digits) makes it km — the last tall glyph is the "k", left out.
 * Metres, or -1 */
static int sc_distance(const sc_u8 *bin, int w, int h, int minh, int *err) {
  int box[8][4], n = sc_glyphs(bin, w, h, minh, box, 8), tall = 0, m = 0, dot = -1;
  sc_u8 g[SC_GW * SC_GH];
  *err = 0;
  /* a glyph reaching the box's top or bottom rows is the light background at a rounded corner, not writing */
  for (int i = 0; i < n; i++)  /* 1.1.12: nor its left or right edge (a light map at the rounded side of the box) */
    if (box[i][2] >= 3 && box[i][3] <= h - 3 && box[i][0] > 4 && box[i][1] < w - 4) {
      for (int j = 0; j < 4; j++)
        box[m][j] = box[i][j];
      m++;
    }
  n = m, m = 0;
  for (int i = 0; i < n; i++)
    if (box[i][3] - box[i][2] > tall)
      tall = box[i][3] - box[i][2];
  for (int i = 0; i < n; i++)
    if ((box[i][3] - box[i][2]) * 100 >= tall * 80) {
      for (int j = 0; j < 4; j++)
        box[m][j] = box[i][j];
      m++;
    }
  n = m;
  for (int i = 0; i + 1 < n && dot < 0; i++) {   /* a dot in the gap after glyph i: set pixels in the lowest third of the digits */
    int bot = box[i][3], top = bot - tall / 3, px = 0, hi = 0;
    for (int x = box[i][1]; x < box[i + 1][0]; x++)
      for (int y = 0; y < h; y++)
        if (bin[y * w + x]) {
          if (y >= top && y < bot + 2)
            px++;
          else
            hi++;
        }
    if (px >= 2 && !hi)
      dot = i;
  }
  int digits = dot >= 0 ? n - 1 : n, v = 0;   /* km: the last tall glyph is the "k" */
  if (digits < 1 || digits > 4 || (dot >= 0 && (dot + 1 >= digits || digits - dot - 1 != 1)))
    return -1;
  int ev[4], dv[4], worst = 0;
  for (int i = 0; i < digits; i++) {
    sc_norm(bin, w, box[i], g);
    dv[i] = sc_digit(g, &ev[i]);
  }
  /* 1.1.5 (12/26 KakaoNavi "1km"): whole kilometres have no dot; the last tall glyph is then the "k", far from every digit */
  int km = 0;
  if (dot < 0 && digits >= 2) {
    for (int i = 0; i + 1 < digits; i++)
      if (ev[i] > worst)
        worst = ev[i];
    if (ev[digits - 1] > 15000 && ev[digits - 1] > 2 * worst)
      km = 1, digits--;
  }
  for (int i = 0; i < digits; i++) {
    if (ev[i] > *err)
      *err = ev[i];
    v = v * 10 + dv[i];
  }
  return km ? v * 1000 : dot >= 0 ? v * 100 : v;   /* "1.6" read as 16 -> 1600 m; "1km" -> 1000 m */
}


/* 1.1.6: the warning's kind, from the ring at (X, Y) w W (picture pixels):
 *   TMAP: a yellow "후면단속" tag above the ring = 후면; in the ring above the limit a camcorder (red and blue lights) = 이동식, a traffic
 *   light (a green lamp) = 신호, the word 구간
 *   KakaoNavi: the word above the limit: 속도 (plain), 박스형, 구간, "신호,속도"
 * Words: dark glyphs (columns) in the band 14..42 % down the ring, 15..85 % across; 4 glyphs, or 3 spread over 3.15 heights = 신호,속도;
 * 3 = 박스형; 2 with a long stroke (55 % of the height) in the right half of the second (간's ㅏ) = 구간, else 속도 */
static int sc_kind(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k, int X, int Yr,
                   int W) {
  int ty0 = Yr - (W * 45) / 100, cx0 = X >> 1, cx1 = (X + W) >> 1, yel = 0, all = 0;
  if (ty0 < 0)
    ty0 = 0;
  if (cx1 > (w >> 1))
    cx1 = w >> 1;
  for (int cy = ty0 >> 1; cy < (Yr >> 1); cy++)
    for (int cx = cx0; cx < cx1; cx++) {
      int cb = U[cy * uvs + cx], cr = V[cy * uvs + cx], l = Y[(2 * cy) * ys + 2 * cx];
      yel += cb < 55 && cr > 130 && cr < 180 && l > 160;
      all++;
    }
  if (all && yel * 100 >= all * 20)
    return 4;
  int y0 = Yr + (W * 14) / 100, y1 = Yr + (W * 42) / 100, x0 = X + (W * 15) / 100, x1 = X + (W * 85) / 100, blue = 0, green = 0;
  if (y1 > h || x1 > w)
    return 0;
  for (int cy = y0 >> 1; cy < (y1 >> 1); cy++)
    for (int cx = x0 >> 1; cx < (x1 >> 1); cx++) {
      int cb = U[cy * uvs + cx], cr = V[cy * uvs + cx], l = Y[(2 * cy) * ys + 2 * cx];
      blue += cb > 170 && cr < 130;
      green += cb < 120 && cr < 115 && l > 60;
    }
  if (blue >= 5)
    return 1;
  if (green >= 4)
    return 5;
  int bw = x1 - x0, bh = y1 - y0;
  if (bw <= 0 || bh <= 2 || bw * bh > (int)sizeof k->bin)
    return 0;
  for (int yy = 0; yy < bh; yy++)
    for (int xx = 0; xx < bw; xx++)
      k->bin[yy * bw + xx] = Y[(y0 + yy) * ys + x0 + xx] <= 100;
  int gb[12][4], gn = sc_glyphs(k->bin, bw, bh, 1, gb, 12), m = 0, th = 0;
  for (int i = 0; i < gn; i++)  /* touching the band's top or bottom: the ring, a panel above it */
    if (gb[i][2] > 0 && gb[i][3] < bh) {
      for (int j = 0; j < 4; j++)
        gb[m][j] = gb[i][j];
      m++;
    }
  gn = m, m = 0;
  for (int i = 0; i < gn; i++)
    if (gb[i][3] - gb[i][2] > th)
      th = gb[i][3] - gb[i][2];
  for (int i = 0; i < gn; i++)
    if ((gb[i][3] - gb[i][2]) * 10 >= th * 6 && gb[i][1] - gb[i][0] >= 3) {
      for (int j = 0; j < 4; j++)
        gb[m][j] = gb[i][j];
      m++;
    }
  if (m >= 4)
    return 5;
  if (m == 3)
    return (gb[2][1] - gb[0][0]) * 100 >= th * 315 ? 5 : 2;
  if (m == 2) {
    int a = gb[1][0] + ((gb[1][1] - gb[1][0]) >> 1), best = 0, gh = gb[1][3] - gb[1][2];
    for (int xx = a; xx < gb[1][1]; xx++) {
      int run = 0;
      for (int yy = gb[1][2]; yy < gb[1][3]; yy++) {
        run = k->bin[yy * bw + xx] ? run + 1 : 0;
        if (run > best)
          best = run;
      }
    }
    return best * 100 >= gh * 55 ? 3 : 0;
  }
  return 0;
}

/* 1.1.6: a section's average speed: yellow digits on a dark panel — KakaoNavi under the distance box ("평균 속도" 66), TMAP over the
 * ring ("평균속도" 76; it takes turns with "남은시간 0:45", left out by its colon). The rows (fy0..fy1, fx0..fx1) are searched; the
 * tallest band of yellow rows is the number. km/h, or -1 */
/* red: also red digits (1.1.15, Naver Map writes the average in red over the limit); bottom: the number's last row (picture rows) */
static int sc_avg2(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k, int fx0, int fy0,
                   int fx1, int fy1, int maxerr, int red, int *bottom) {
  if (fx0 < 0) fx0 = 0;
  if (fy0 < 0) fy0 = 0;
  if (fx1 > w) fx1 = w;
  if (fy1 > h) fy1 = h;
  int bw = fx1 - fx0, bh = fy1 - fy0;
  if (bw <= 8 || bh <= 8 || bw * bh > (int)sizeof k->bin)
    return -1;
  for (int yy = 0; yy < bh; yy++)
    for (int xx = 0; xx < bw; xx++) {
      int px = fx0 + xx, py = fy0 + yy, cb = U[(py >> 1) * uvs + (px >> 1)], cr = V[(py >> 1) * uvs + (px >> 1)];
      k->bin[yy * bw + xx] = (Y[py * ys + px] >= 120 && cb <= 75 && cr >= 125 && cr <= 180) ||  /* the digits Cb ~45; an orange road ~85 */
                             (red && Y[py * ys + px] >= 60 && cr >= 175 && cb <= 140);
    }
  int by0 = -1, by1 = -1;  /* the tallest run of rows holding yellow */
  for (int yy = 0; yy < bh;) {
    int any = 0;
    for (int xx = 0; xx < bw && !any; xx++)
      any = k->bin[yy * bw + xx];
    if (!any) {
      yy++;
      continue;
    }
    int s0 = yy;
    for (; yy < bh; yy++) {
      int a2 = 0;
      for (int xx = 0; xx < bw && !a2; xx++)
        a2 = k->bin[yy * bw + xx];
      if (!a2)
        break;
    }
    if (yy - s0 > by1 - by0)
      by0 = s0, by1 = yy;
  }
  if (by0 < 0 || by1 - by0 < 10)
    return -1;
  const sc_u8 *band = k->bin + by0 * bw;
  int rh = by1 - by0, gb[8][4], gn = sc_glyphs(band, bw, rh, 1, gb, 8), tall = 0, m = 0, first = -1, last = -1;
  for (int i = 0; i < gn; i++)
    if (gb[i][3] - gb[i][2] > tall)
      tall = gb[i][3] - gb[i][2];
  for (int i = 0; i < gn; i++)
    if ((gb[i][3] - gb[i][2]) * 100 >= tall * 80) {
      if (first < 0)
        first = i;
      last = i;
    }
  for (int i = first + 1; i < last; i++)  /* a short glyph between digits: the colon of a time */
    if ((gb[i][3] - gb[i][2]) * 100 < tall * 80)
      return -1;
  sc_u8 g[SC_GW * SC_GH];
  int v = 0, worst = 0;
  for (int i = 0; i < gn; i++) {
    if ((gb[i][3] - gb[i][2]) * 100 < tall * 80)
      continue;
    int e;
    sc_norm(band, bw, gb[i], g);
    v = v * 10 + sc_digit(g, &e);
    if (e > worst)
      worst = e;
    m++;
  }
  if (m < 2 || m > 3 || worst > maxerr || v < 5 || v > 250)
    return -1;
  if (bottom)
    *bottom = fy0 + by1;
  return v;
}
static int sc_avg(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k, int fx0, int fy0,
                  int fx1, int fy1, int maxerr) {
  return sc_avg2(Y, U, V, w, h, ys, uvs, k, fx0, fy0, fx1, fy1, maxerr, 0, 0);
}

/* a white (neutral, bright) picture pixel: Naver Map's section panel texts */
static int sc_white_at(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int ys, int uvs, int px, int py) {
  int cb = U[(py >> 1) * uvs + (px >> 1)], cr = V[(py >> 1) * uvs + (px >> 1)];
  return Y[py * ys + px] >= 170 && cb >= 108 && cb <= 148 && cr >= 108 && cr <= 148;
}

/* 1.1.15 (12/27 Naver Map, inside a section): the ring alone (no distance box), and under it a dark panel: "구간평균" over the average
 * (yellow, red when over the limit), then "남은 구간" over the distance left ("2.1km", "703m", white) and the time left ("02:26").
 * The average as sc_avg (red too); the distance: of the white bands of rows under the average, the first after the label (1.1.22: not
 * by height: the time's band can be the tallest), read like a box. 0 when no such panel (avg, dist set otherwise) */
static int sc_naver_section(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k, int X,
                            int below, int W, int maxerr, int *avg, int *dist) {
  int bot = -1;
  int a = sc_avg2(Y, U, V, w, h, ys, uvs, k, X - W / 10, below, X + W + W / 10, below + W, maxerr, 1, &bot);
  if (a < 0 || bot < 0)
    return 0;
  int fx0 = X - W / 10, fx1 = X + W + W / 10, fy0 = bot + 2, fy1 = bot + (W * 13) / 10;
  if (fx0 < 0) fx0 = 0;
  if (fx1 > w) fx1 = w;
  if (fy1 > h) fy1 = h;
  int bw = fx1 - fx0, bh = fy1 - fy0;
  if (bw <= 8 || bh <= 8)
    return 0;
  int rb0[8], rb1[8], nb = 0;  /* bands of rows holding white */
  for (int yy = 0; yy < bh && nb < 8;) {
    int any = 0;
    for (int xx = 0; xx < bw && !any; xx++)
      any = sc_white_at(Y, U, V, ys, uvs, fx0 + xx, fy0 + yy);
    if (!any) {
      yy++;
      continue;
    }
    rb0[nb] = yy;
    for (yy++; yy < bh; yy++) {
      int a2 = 0;
      for (int xx = 0; xx < bw && !a2; xx++)
        a2 = sc_white_at(Y, U, V, ys, uvs, fx0 + xx, fy0 + yy);
      if (!a2)
        break;
    }
    rb1[nb] = yy;
    nb++;
  }
  /* 1.1.22 (12/27 Naver Map, the evening drive: "3.5km / 02:35" read as 235 m, "1.6km / 00:01" as 1 m, "141m / 00:00" as 0 m): the
     time's band can take in the map's white under the panel and grow taller than the distance's, and then the first band as tall as
     the tallest was the time. Now by place, not height: the "남은 구간" label (when white enough to make a band) starts about 24 % of the
     ring's width under the average, the distance about 49 %, the time about 86 %: the distance is the first band of 8 rows or more
     starting 36 % or more down (dust and the label above that) */
  int pick = -1;
  for (int i = 0; i < nb && pick < 0; i++)
    if (rb0[i] * 100 >= W * 36 && rb1[i] - rb0[i] >= 8)
      pick = i;
  if (pick < 0)
    return 0;
  int y0 = fy0 + rb0[pick] - 4, y1 = fy0 + rb1[pick] + 4, fh = y1 - y0;  /* 4 empty rows round it, as in a box */
  if (y0 < 0 || y1 > h || bw * fh > (int)sizeof k->bin)
    return 0;
  for (int yy = 0; yy < fh; yy++)
    for (int xx = 0; xx < bw; xx++)
      k->bin[yy * bw + xx] = yy >= 3 && yy < fh - 3 && sc_white_at(Y, U, V, ys, uvs, fx0 + xx, y0 + yy);
  int e = 0, d = sc_distance(k->bin, bw, fh, ((rb1[pick] - rb0[pick]) * 6) / 10, &e);
  if (d < 0 || e > maxerr)
    return 0;
  *avg = a;
  *dist = d;
  return 1;
}

#define SC_LABEL_FOUR 6  /* sc_label_kind: a four-glyph label (신호과속 / 구간단속): the caller decides by the ring's traffic light */
#define SC_LABEL_SPEED 7  /* 1.1.44: a four-glyph label whose first tall stroke is early: 과속단속 (or 신호과속) — not a section */
/* 1.1.11 (12/26 Naver Map): the kind on a yellow label under the distance box ("박스형", "신호과속", 1.1.15 "구간단속"): told by the
 * word's width (3 or 4 glyphs). The label's rows: from the box's bottom, as wide as the box. 2 (박스형), 6 (four glyphs) or 0 */
static int sc_label_kind(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k, int fx0,
                         int fy0, int fw, int fh) {
  if (fx0 < 0 || fy0 < 0 || fx0 + fw > w || fy0 + fh > h || fw <= 8 || fh <= 6 || fw * fh > (int)sizeof k->bin)
    return 0;
  int yel = 0, all = 0;
  for (int yy = 0; yy < fh; yy++)
    for (int xx = 0; xx < fw; xx++) {
      int px = fx0 + xx, py = fy0 + yy, cb = U[(py >> 1) * uvs + (px >> 1)], cr = V[(py >> 1) * uvs + (px >> 1)];
      yel += Y[py * ys + px] > 150 && cb < 80 && cr > 130 && cr < 185;
      all++;
      k->bin[yy * fw + xx] = Y[py * ys + px] <= 90;
    }
  if (yel * 100 < all * 30)
    return 0;
  int gb[10][4], gn = sc_glyphs(k->bin, fw, fh, 1, gb, 10), th = 0, x0 = -1, x1 = -1;
  for (int i = 0; i < gn; i++)
    if (gb[i][3] - gb[i][2] > th)
      th = gb[i][3] - gb[i][2];
  for (int i = 0; i < gn; i++)  /* the word's span over its glyphs as tall as 60 % of the tallest (touching glyphs merge: no count) */
    if ((gb[i][3] - gb[i][2]) * 10 >= th * 6 && gb[i][1] - gb[i][0] >= 3) {
      if (x0 < 0)
        x0 = gb[i][0];
      x1 = gb[i][1];
    }
  if (x0 < 0 || th < 6)
    return 0;
  int span = x1 - x0;  /* 12/27: 박스형 2.7 heights, 신호과속 / 구간단속 3.8 */
  if (span * 100 < th * 330)
    return span * 100 >= th * 220 ? 2 : 0;
  /* 1.1.44 (X2 12/29, Naver "과속단속" read as a section): the first column with an unbroken dark run over 70 % of the tallest glyph — 과's ㅏ at ~17 %
     of the word, 구간's first at ~42 % (구 has no tall stroke); 신호과속 ~18 % (its traffic light decides in the caller) */
  int y0 = fh, y1 = 0;
  for (int i = 0; i < gn; i++)
    if ((gb[i][3] - gb[i][2]) * 10 >= th * 6) {
      if (gb[i][2] < y0) y0 = gb[i][2];
      if (gb[i][3] > y1) y1 = gb[i][3];
    }
  for (int xx = x0; xx < x1 && xx < fw; xx++) {  /* 1.1.45: the glyph boxes end one past (x1, y1) */
    int d = 0, run = 0;  /* the longest unbroken dark run: 구's column under ㄱ stacks three short pieces (12/29 real label) */
    for (int yy = y0; yy < y1 && yy < fh; yy++) {
      run = k->bin[yy * fw + xx] ? run + 1 : 0;
      if (run > d)
        d = run;
    }
    if (d * 10 >= th * 7)
      return (xx - x0) * 100 < span * 32 ? SC_LABEL_SPEED : SC_LABEL_FOUR;
  }
  return SC_LABEL_FOUR;
}

static int sc_limit_ok(int v) { /* 20, 30 .. 120 (no %: no EABI helper) */
  for (int k = 20; k <= 120; k += 10)
    if (v == k)
      return 1;
  return 0;
}

/* the warnings in one picture (y: luma w x h, stride ys; u, v: chroma w/2 x h/2, stride uvs); how many, at most SC_MAXWARN */
/* 1.1.5 (12/26 KakaoNavi): a small red map icon touching the ring widened the part (108 x 114, not "ring over box") and the warning
   went unread: columns with fewer than an eighth of the height in this part are cut from both sides */
static void sc_trim_sparse(const struct sc_work *k, int cw, int id, int *x, int y, int *cw2, int chh) {
  for (int side = 0; side < 2 && *cw2 > 0; side++)
    for (;;) {
      int xx = side ? *x + *cw2 - 1 : *x, c = 0;
      for (int yy = y; yy < y + chh; yy++)
        c += k->lab[yy * cw + xx] == id;
      if (c * 8 >= chh || *cw2 <= 1)
        break;
      if (!side)
        (*x)++;
      (*cw2)--;
    }
}

/* 1.1.20 (12/27 Naver Map, stopped at a light): the small road-limit sign beside the warning touches its ring (one part 98 wide over a
   ring of 84). The distance box under the ring is as wide as the ring: when the part reaches past the box's columns only in its top
   40 % (the small sign's arc; a ring's own sides are widest at its middle), it is cut to the box's columns and its top row taken again
   from them */
static void sc_trim_side_sign(const struct sc_work *k, int cw, int id, int *x, int *y, int *cw2, int *chh) {
  if (*cw2 < 15 || *chh <= 8)
    return;
  int b0 = -1, b1 = -1;
  for (int xx = *x; xx < *x + *cw2; xx++) {
    int c = 0;
    for (int yy = *y + *chh - *chh / 8; yy < *y + *chh; yy++)
      c += k->lab[yy * cw + xx] == id;
    if (c) {
      if (b0 < 0)
        b0 = xx;
      b1 = xx;
    }
  }
  if (b0 < 0 || (b1 - b0 + 1) * 100 < *cw2 * 55 || b1 - b0 + 1 >= *cw2)
    return;
  for (int yy = *y + (*chh * 40) / 100; yy < *y + *chh; yy++)
    for (int xx = *x; xx < *x + *cw2; xx++)
      if ((xx < b0 || xx > b1) && k->lab[yy * cw + xx] == id)
        return;  /* reaching out low: the ring's own side */
  int top = -1;
  for (int yy = *y; yy < *y + *chh && top < 0; yy++)
    for (int xx = b0; xx <= b1 && top < 0; xx++)
      if (k->lab[yy * cw + xx] == id)
        top = yy;
  *chh -= top - *y;
  *y = top;
  *x = b0;
  *cw2 = b1 - b0 + 1;
}

/* 1.1.34 (12/28 TMAP at night: the map's small camera icon touching the warning ring's upper side, 138 x 126 read as one): where the
   ring's rows just below its middle are clearly narrower than the part and something sticks out above them, the part is that narrower
   span (from its own top) */
static void sc_trim_top_icon(const struct sc_work *k, int cw, int id, int *x, int *y, int *cw2, int *chh) {
  if (*cw2 < 30 || *chh < 30)
    return;
  int r0 = *y + (*chh * 50) / 100, r1 = *y + (*chh * 70) / 100, l = -1, r = -1;
  for (int yy = r0; yy < r1; yy++)
    for (int xx = *x; xx < *x + *cw2; xx++)
      if (k->lab[yy * cw + xx] == id) {
        if (l < 0 || xx < l)
          l = xx;
        if (xx > r)
          r = xx;
      }
  if (l < 0 || (r - l + 1) * 100 > *cw2 * 88)
    return;
  int out = 0;
  for (int yy = *y; yy < r0 && !out; yy++)
    for (int xx = *x; xx < *x + *cw2 && !out; xx++)
      out = (xx < l - 1 || xx > r + 1) && k->lab[yy * cw + xx] == id;
  if (!out)
    return;
  int top = -1;
  for (int yy = *y; yy < *y + *chh && top < 0; yy++)
    for (int xx = l; xx <= r && top < 0; xx++)
      if (k->lab[yy * cw + xx] == id)
        top = yy;
  *chh -= top - *y;
  *y = top;
  *x = l;
  *cw2 = r - l + 1;
}

/* the white middle half of the ring, in luma (full size); 1.1.5: KakaoNavi tints the whole screen red while speeding: the white turns
   pink (luma ~175, Cr ~170). 1 when 45 % of it is white */
static int sc_white_middle(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int ys, int uvs, int x, int y, int cw2, int rh) {
  int wht = 0, all = 0;
  for (int yy = 2 * (y + rh / 4); yy < 2 * (y + 3 * rh / 4); yy++)
    for (int xx = 2 * (x + cw2 / 4); xx < 2 * (x + 3 * cw2 / 4); xx++) {
      int cx = xx >> 1, cy = yy >> 1, l = Y[yy * ys + xx], cb = U[cy * uvs + cx], cr = V[cy * uvs + cx];
      wht += (l >= 200 && cb >= 108 && cb <= 148 && cr >= 108 && cr <= 148) || (l >= 155 && cb >= 100 && cb <= 135 && cr > 148 && cr <= 185);
      all++;
    }
  return wht * 100 >= all * 45;
}

static int sc_find(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k,
                   struct sc_warn *out, int maxerr) {
  int cw = w >> 1, ch = h >> 1, nc = 0, nw = 0, ids = 0;
  k->near = 0;
  /* 1.1.44 (BMW X2 10.25", 1440x540): the work buffers are sized by area (half-size picture), not by width */
  if ((w >> 1) * (h >> 1) > (SC_MAXW / 2) * (SC_MAXH / 2) || w < 64 || h < 64)
    return 0;
  for (int y = 0; y < ch; y++)
    for (int x = 0; x < cw; x++) {
      int cr = V[y * uvs + x], cb = U[y * uvs + x], l = Y[(2 * y) * ys + 2 * x];
      k->red[y * cw + x] = (sc_u8)(cr >= 190 && cb <= 135 && l >= 45 && l <= 185);
      k->lab[y * cw + x] = 0;
    }
  /* connected parts (8-neighbours), flood fill with an explicit stack */
  /* 1.0.30: every part gets its own label (up to 65535), only the big ones a slot: many small red parts (a congested road on the
     map) used to fill the 512 slots before the warning was reached */
  for (int y = 0; y < ch && nc < SC_MAXCOMP && ids < 65535; y++)
    for (int x = 0; x < cw && nc < SC_MAXCOMP && ids < 65535; x++) {
      if (!k->red[y * cw + x] || k->lab[y * cw + x])
        continue;
      int id = ++ids, sp = 0, n = 0, x0 = x, x1 = x, y0 = y, y1 = y;
      k->lab[y * cw + x] = (sc_u16)id;
      /* the stack holds (x, y) pairs: an index (up to 640 x 360) would not fit 16 bits */
      k->stack[sp++] = (sc_u16)x;
      k->stack[sp++] = (sc_u16)y;
      while (sp) {
        int py = k->stack[--sp], px = k->stack[--sp];
        n++;
        if (px < x0) x0 = px;
        if (px > x1) x1 = px;
        if (py < y0) y0 = py;
        if (py > y1) y1 = py;
        for (int dy = -1; dy <= 1; dy++)
          for (int dx = -1; dx <= 1; dx++) {
            int qx = px + dx, qy = py + dy;
            if (qx < 0 || qy < 0 || qx >= cw || qy >= ch)
              continue;
            int qi = qy * cw + qx;
            if (k->red[qi] && !k->lab[qi] && sp + 2 <= (int)(sizeof k->stack / sizeof k->stack[0])) {
              k->lab[qi] = (sc_u16)id;
              k->stack[sp++] = (sc_u16)qx;
              k->stack[sp++] = (sc_u16)qy;
            }
          }
      }
      if (n < SC_MINPART)
        continue;
      k->comp[nc].x0 = x0;
      k->comp[nc].y0 = y0;
      k->comp[nc].x1 = x1 + 1;
      k->comp[nc].y1 = y1 + 1;
      k->comp[nc].n = n;
      k->comp[nc].id = id;
      nc++;
    }
  for (int i = 0; i < nc && nw < SC_MAXWARN; i++) {
    int x = k->comp[i].x0, y = k->comp[i].y0, cw2 = k->comp[i].x1 - x, chh = k->comp[i].y1 - y, id = k->comp[i].id;
    sc_trim_sparse(k, cw, id, &x, y, &cw2, chh);
    sc_trim_side_sign(k, cw, id, &x, &y, &cw2, &chh);
    sc_trim_top_icon(k, cw, id, &x, &y, &cw2, &chh);
    /* 1.1.15 (12/27 Naver Map, inside a section): the speed panel covers the ring's top (78 x 66): a ring down to 78 % as tall as wide,
       its digits 8..55 % of the width above its bottom */
    const int cut = chh * 100 < cw2 * 85 && chh * 100 >= cw2 * 78;  /* the limit's band then counted up from the ring's bottom */
    /* 1.1.29 (12/28: TMAP's warnings while guiding, none read): a red part the size of a warning ring (the map's camera icons are
       under 60 px) that is not read below is a near miss */
    int big = cw2 >= 30 && cw2 <= 75 && chh * 100 >= cw2 * 60 && chh * 100 <= cw2 * 220;
    if (big) {  /* 1.1.33 (12/28 TMAP: the 교통약자 sign, a filled triangle over its red box, took the kept pictures): only a hollow one —
                   a ring's middle third has little red */
      int r = 0, a = 0;
      for (int yy = y + chh / 3; yy < y + chh * 2 / 3; yy++)
        for (int xx = x + cw2 / 3; xx < x + cw2 * 2 / 3; xx++, a++)
          r += k->lab[yy * cw + xx] == (sc_u16)id;
      big = r * 5 < a;
      /* and round on top: a ring's red is wide an eighth down (two thirds of it), a sign's triangle there only a point */
      int l = -1, rr = -1, yy = y + cw2 / 8;
      for (int xx = x; xx < x + cw2; xx++)
        if (k->lab[yy * cw + xx] == (sc_u16)id) {
          if (l < 0)
            l = xx;
          rr = xx;
        }
      if (big && (l < 0 || (rr - l + 1) * 10 < cw2 * 4))
        big = 0;
    }
    k->near |= big;
    if (cw2 < 15 || cw2 > 150 || (chh * 100 < cw2 * 85 && !cut) || chh * 100 > cw2 * 150)
      continue;
    int merged = chh * 100 > cw2 * 112, rh = merged ? cw2 : chh, px = 0;
    for (int yy = y; yy < y + rh; yy++)
      for (int xx = x; xx < x + cw2; xx++)
        px += k->lab[yy * cw + xx] == id;
    if (px * 100 < cw2 * rh * 12 || px * 100 > cw2 * rh * 55)
      continue;
    if (!sc_white_middle(Y, U, V, ys, uvs, x, y, cw2, rh))
      continue;
    /* the box (chroma coordinates) */
    int bx = -1, by = 0, bw = 0, bh = 0;
    if (merged) {
      /* 1.1.2 (12/26 KakaoNavi day map): the box starts at the first solid row (70 % red over the ring's width); the ring's lower arc
         also has half its row red, and starting there put the white disc's bottom into the box's digits ("233m" read 2337) */
      int ys0 = -1, ye = -1;
      for (int yy = y + (rh * 7) / 10; yy < y + chh; yy++) {
        int r = 0;
        for (int xx = x; xx < x + cw2; xx++)
          r += k->red[yy * cw + xx];
        if (ys0 < 0 ? r * 100 >= cw2 * 70 : r * 2 >= cw2) {
          if (ys0 < 0)
            ys0 = yy;
          ye = yy + 1;
        }
      }
      if (ys0 >= 0) {
        int xa = x + cw2, xb = x - 1;
        for (int yy = ys0; yy < ye; yy++)
          for (int xx = x; xx < x + cw2; xx++)
            if (k->red[yy * cw + xx]) {
              if (xx < xa) xa = xx;
              if (xx > xb) xb = xx;
            }
        bx = xa, by = ys0, bw = xb - xa + 1, bh = ye - ys0;
      }
    } else {
      for (int j = 0; j < nc; j++) {
        int jx = k->comp[j].x0, jy = k->comp[j].y0, jw = k->comp[j].x1 - jx, jh = k->comp[j].y1 - jy;
        int dc = (jx * 2 + jw) - (x * 2 + cw2);
        if (j == i || dc * 4 > cw2 * 2 || -dc * 4 > cw2 * 2)
          continue;
        if (jy * 4 >= y * 4 + rh * 3 && jy * 5 <= y * 5 + rh * 6 && jw * 10 >= cw2 * 6 && jw * 10 <= cw2 * 14 && jh * 20 >= rh * 3 &&
            jh * 2 <= rh && k->comp[j].n * 20 >= jw * jh * 11) {
          bx = jx, by = jy, bw = jw, bh = jh;
        }
      }
    }
    /* the limit: dark luma in the ring's middle band (full size) */
    int lx0 = 2 * x + (2 * cw2 * 15) / 100, lx1 = 2 * x + (2 * cw2 * 85) / 100, ly0 = 2 * y + (2 * rh * 42) / 100,
        ly1 = 2 * y + (2 * rh * 82) / 100, lw = lx1 - lx0, lh = ly1 - ly0, e1 = 0, e2 = 0;
    /* 1.1.11 (12/26 Naver Map): the distance box covers the ring's lower part (the ring 84 wide, the box from 66 down): the limit's
       band from 36 % down (under the camcorder icon) to just above the box */
    if (bx >= 0 && by < y + (rh * 82) / 100) {
      ly0 = 2 * y + (2 * rh * 36) / 100;
      ly1 = 2 * by - 2;
      lh = ly1 - ly0;
    }
    if (cut && bx < 0) {
      ly0 = 2 * (y + chh) - (2 * cw2 * 55) / 100;
      ly1 = 2 * (y + chh) - (2 * cw2 * 8) / 100;
      lh = ly1 - ly0;
    }
    if (lw <= 0 || lh <= 0 || lw * lh > (int)sizeof k->bin)
      continue;
    for (int yy = 0; yy < lh; yy++)
      for (int xx = 0; xx < lw; xx++)
        k->bin[yy * lw + xx] = Y[(ly0 + yy) * ys + lx0 + xx] <= 90;
    int lim = sc_number(k->bin, lw, lh, (2 * rh * 18) / 100, &e1, 3);
    /* 1.1.32 (12/28 car photos: TMAP while guiding, a plain camera): no icon over the limit, so its digits sit in the ring's middle and
       their top is above the band: read again from 20 % down (only when the first read failed: an icon over them stays out) */
    if (!sc_limit_ok(lim) || e1 > maxerr) {
      const int ly2 = 2 * y + (2 * rh * 20) / 100, lh2 = ly1 - ly2;
      if (ly2 >= ly0 || lh2 <= 0 || lw * lh2 > (int)sizeof k->bin)
        continue;
      for (int yy = 0; yy < lh2; yy++)
        for (int xx = 0; xx < lw; xx++)
          k->bin[yy * lw + xx] = Y[(ly2 + yy) * ys + lx0 + xx] <= 90;
      lim = sc_number(k->bin, lw, lh2, (2 * rh * 18) / 100, &e1, 3);
      if (!sc_limit_ok(lim) || e1 > maxerr)
        continue;
    }
    int dist = -1;
    if (bx >= 0) {
      int fx = 2 * bx, fy = 2 * by, fw = 2 * bw, fh = 2 * bh;
      if (fw * fh <= (int)sizeof k->bin && fx + fw <= w && fy + fh <= h) {
        /* 1.1.2: 3 px border left out — on a light map the white background shows at the box's rounded corners and made a tall
           "glyph" at the edge */
        for (int yy = 0; yy < fh; yy++)
          for (int xx = 0; xx < fw; xx++)
            k->bin[yy * fw + xx] = yy >= 3 && xx >= 3 && yy < fh - 3 && xx < fw - 3 && Y[(fy + yy) * ys + fx + xx] >= 185;
        dist = sc_distance(k->bin, fw, fh, (fh * 4) / 10, &e2);
        if (e2 > maxerr)
          dist = -1;
        /* 1.1.3: TMAP's rear camera writes "통과중" (passing) in the box instead of a distance: a box as wide as most of the ring with
           light writing that is no number = 0 m */
        if (dist < 0 && bw * 10 >= cw2 * 6) {   /* three wide glyphs (Hangul, about square), not narrow digits */
          int gb[8][4], gn = sc_glyphs(k->bin, fw, fh, (fh * 4) / 10, gb, 8), wide = 0;
          for (int g = 0; g < gn; g++)
            wide += (gb[g][1] - gb[g][0]) * 100 >= (gb[g][3] - gb[g][2]) * 85;
          if (gn >= 3 && wide >= 2) {
            dist = 0;
            e2 = 0;
          }
        }
      }
    }
    int navAvg = -1;
    if (dist < 0 && bx < 0) {  /* 1.1.15: Naver Map inside a section: the ring over the average and the distance left */
      int nd = -1;
      if (sc_naver_section(Y, U, V, w, h, ys, uvs, k, 2 * x, 2 * y + 2 * chh + 2, 2 * cw2, maxerr, &navAvg, &nd))
        dist = nd, e2 = 0;
    }
    if (dist < 0) /* a ring without a readable box: a camera icon on the map, not the warning */
      continue;
    out[nw].limit = lim;
    out[nw].dist = dist;
    out[nw].x = 2 * x;
    out[nw].y = 2 * y;
    out[nw].w = 2 * cw2;
    out[nw].err = e1 > e2 ? e1 : e2;
    out[nw].kind = sc_kind(Y, U, V, w, h, ys, uvs, k, 2 * x, 2 * y, 2 * cw2);
    if (bx >= 0) {  /* Naver Map: a yellow label under the box decides (its camcorder icon in the ring is no word) */
      int lk = sc_label_kind(Y, U, V, w, h, ys, uvs, k, 2 * bx, 2 * (by + bh), 2 * bw, (2 * cw2 * 30) / 100);
      if (lk == 2)
        out[nw].kind = 2;
      else if (lk == SC_LABEL_FOUR)  /* "신호과속" with its traffic light, else "구간단속" */
        out[nw].kind = out[nw].kind == 5 ? 5 : 3;
      else if (lk == SC_LABEL_SPEED)  /* 1.1.44: "과속단속" (a plain camera), "신호과속" with its traffic light */
        out[nw].kind = out[nw].kind == 5 ? 5 : 0;
    }
    out[nw].avg = -1;
    if (navAvg >= 0)
      out[nw].kind = 3, out[nw].avg = navAvg;
    else if (out[nw].kind == 3) {  /* a section: its average under the box (KakaoNavi) or over the ring (TMAP) */
      int W = 2 * cw2, under = bx >= 0 ? 2 * (by + bh) : 2 * y + 2 * chh;
      out[nw].avg = sc_avg(Y, U, V, w, h, ys, uvs, k, 2 * x - W / 10, under, 2 * x + W + W / 10, under + (W * 14) / 10, maxerr);
      if (out[nw].avg < 0)
        out[nw].avg = sc_avg(Y, U, V, w, h, ys, uvs, k, 2 * x - W / 10, 2 * y - W, 2 * x + W + W / 10, 2 * y, maxerr);
    }
    else if (out[nw].kind == 0) {
      /* 1.2.2 (car 1/1, TMAP at night, 87 pictures inside a section: 80 km/h, 4.9 km down to 20 m, the ring 76 px lower than a
       * plain warning's - under the average's panel - and every one read as a plain camera): the word 구간 in the ring was not
       * read, so the average was never looked for. A ring with no word read, over which an average speed can be read (yellow;
       * "남은시간 0:41" drops out by its colon), is a section all the same. Yellow only, and only over the ring: KakaoNavi and
       * Naver Map write the car's own speed in red over the ring when speeding (all 20 recordings replayed: with red allowed 55
       * plain cameras became sections, with yellow alone none changes), and TMAP writes it under the box. */
      int W = 2 * cw2, a = sc_avg(Y, U, V, w, h, ys, uvs, k, 2 * x - W / 10, 2 * y - W, 2 * x + W + W / 10, 2 * y - 2, maxerr);
      if (a >= 5 && a <= 250)
        out[nw].kind = 3, out[nw].avg = a;
    }
    nw++;
  }
  if (nw)
    k->near = 0;
  return nw;
}

#endif
