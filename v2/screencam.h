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
};

/* work memory: the caller gives one of these (about 1.5 MB) */
struct sc_work {
  sc_u16 lab[(SC_MAXW / 2) * (SC_MAXH / 2)];
  sc_u8 red[(SC_MAXW / 2) * (SC_MAXH / 2)];
  sc_u16 stack[(SC_MAXW / 2) * (SC_MAXH / 2)];
  struct { int x0, y0, x1, y1, n, id; } comp[SC_MAXCOMP];  /* the parts big enough to be a ring or a box */
  sc_u8 bin[256 * 128];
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
  for (int i = 0; i < n; i++)
    if (box[i][2] >= 3 && box[i][3] <= h - 3) {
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
    if (ev[digits - 1] > 8000 && ev[digits - 1] > 2 * worst)
      km = 1, digits--;
  }
  for (int i = 0; i < digits; i++) {
    if (ev[i] > *err)
      *err = ev[i];
    v = v * 10 + dv[i];
  }
  return km ? v * 1000 : dot >= 0 ? v * 100 : v;   /* "1.6" read as 16 -> 1600 m; "1km" -> 1000 m */
}

static int sc_limit_ok(int v) { /* 20, 30 .. 120 (no %: no EABI helper) */
  for (int k = 20; k <= 120; k += 10)
    if (v == k)
      return 1;
  return 0;
}

/* the warnings in one picture (y: luma w x h, stride ys; u, v: chroma w/2 x h/2, stride uvs); how many, at most SC_MAXWARN */
static int sc_find(const sc_u8 *Y, const sc_u8 *U, const sc_u8 *V, int w, int h, int ys, int uvs, struct sc_work *k,
                   struct sc_warn *out, int maxerr) {
  int cw = w >> 1, ch = h >> 1, nc = 0, nw = 0, ids = 0;
  if (w > SC_MAXW || h > SC_MAXH || w < 64 || h < 64)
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
    /* 1.1.5 (12/26 KakaoNavi): a small red map icon touching the ring widened the part (108 x 114, not "ring over box") and the
       warning went unread: columns with fewer than an eighth of the height in this part are cut from both sides */
    for (int side = 0; side < 2 && cw2 > 0; side++)
      for (;;) {
        int xx = side ? x + cw2 - 1 : x, c = 0;
        for (int yy = y; yy < y + chh; yy++)
          c += k->lab[yy * cw + xx] == id;
        if (c * 8 >= chh || cw2 <= 1)
          break;
        if (!side)
          x++;
        cw2--;
      }
    if (cw2 < 15 || cw2 > 150 || chh * 100 < cw2 * 85 || chh * 100 > cw2 * 150)
      continue;
    int merged = chh * 100 > cw2 * 112, rh = merged ? cw2 : chh, px = 0;
    for (int yy = y; yy < y + rh; yy++)
      for (int xx = x; xx < x + cw2; xx++)
        px += k->lab[yy * cw + xx] == id;
    if (px * 100 < cw2 * rh * 12 || px * 100 > cw2 * rh * 55)
      continue;
    /* white middle: the middle half of the ring, in luma (full size) */
    int wht = 0, all = 0;
    for (int yy = 2 * (y + rh / 4); yy < 2 * (y + 3 * rh / 4); yy++)
      for (int xx = 2 * (x + cw2 / 4); xx < 2 * (x + 3 * cw2 / 4); xx++) {
        int cx = xx >> 1, cy = yy >> 1;
        int l = Y[yy * ys + xx], cb = U[cy * uvs + cx], cr = V[cy * uvs + cx];
        /* 1.1.5: KakaoNavi tints the whole screen red while speeding: the white middle turns pink (luma ~175, Cr ~170) */
        wht += (l >= 200 && cb >= 108 && cb <= 148 && cr >= 108 && cr <= 148) || (l >= 155 && cb >= 100 && cb <= 135 && cr > 148 && cr <= 185);
        all++;
      }
    if (wht * 100 < all * 45)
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
    if (lw <= 0 || lh <= 0 || lw * lh > (int)sizeof k->bin)
      continue;
    for (int yy = 0; yy < lh; yy++)
      for (int xx = 0; xx < lw; xx++)
        k->bin[yy * lw + xx] = Y[(ly0 + yy) * ys + lx0 + xx] <= 90;
    int lim = sc_number(k->bin, lw, lh, (2 * rh * 18) / 100, &e1, 3);
    if (!sc_limit_ok(lim) || e1 > maxerr)
      continue;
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
          for (int i = 0; i < gn; i++)
            wide += (gb[i][1] - gb[i][0]) * 100 >= (gb[i][3] - gb[i][2]) * 85;
          if (gn >= 3 && wide >= 2) {
            dist = 0;
            e2 = 0;
          }
        }
      }
    }
    if (dist < 0) /* a ring without a readable box: a camera icon on the map, not the warning */
      continue;
    out[nw].limit = lim;
    out[nw].dist = dist;
    out[nw].x = 2 * x;
    out[nw].y = 2 * y;
    out[nw].w = 2 * cw2;
    out[nw].err = e1 > e2 ? e1 : e2;
    nw++;
  }
  return nw;
}

#endif
