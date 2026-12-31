#!/usr/bin/env python3
"""1.0.28: v2/screencam.h (the speed camera warning read from a decoded CarPlay picture) on synthetic pictures.

A KakaoNavi-style warning (red ring, white disc with black digits, red box with white digits) is drawn in I420 at two sizes and two
places, with the box touching the ring (full screen) and apart; the digits are the templates themselves, scaled up. Also: a small
red ring without a box (the map's camera icon) and a picture with no warning give nothing.

    python3 v2/test_screencam.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include "screencam.h"
int main(int argc, char **argv) {
  int w = atoi(argv[1]), h = atoi(argv[2]), ys = atoi(argv[3]);
  FILE *f = fopen(argv[4], "rb");
  size_t n = (size_t)ys * h + 2 * (size_t)(ys / 2) * (h / 2);
  unsigned char *b = malloc(n);
  if (fread(b, 1, n, f) != n) return 2;
  static struct sc_work k;
  struct sc_warn o[4];
  int c = sc_find(b, b + ys * h, b + ys * h + (ys / 2) * (h / 2), w, h, ys, ys / 2, &k, o, 9000);
  for (int i = 0; i < c; i++) printf("%d %d %d %d %d %d %d\n", o[i].limit, o[i].dist, o[i].x, o[i].y, o[i].w, o[i].kind, o[i].avg);
  return 0;
}
'''


def digits_table():
    t = (HERE / 'screencam_digits.h').read_text()
    rows = re.findall(r'\{([0-9 ,]+)\}', t)
    return [[int(v) for v in r.split(',')] for r in rows]  # 18 rows of 12, row by row


class Pic:
    """an I420 picture of a dark map (stride ys >= w, as OpenH264 gives); plain Python, no numpy (CI)"""

    def __init__(self, w, h, ys):
        self.w, self.h, self.ys = w, h, ys
        self.Y = bytearray([60]) * (ys * h)
        self.U = bytearray([128]) * ((ys // 2) * (h // 2))
        self.V = bytearray([128]) * ((ys // 2) * (h // 2))

    def put(self, x, y, l, u, v):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.Y[y * self.ys + x] = l
            if not (x & 1) and not (y & 1):
                i = (y >> 1) * (self.ys // 2) + (x >> 1)
                self.U[i], self.V[i] = u, v

    def bytes(self):
        return bytes(self.Y + self.U + self.V)


def text(p, tbl, x, y, gh, val, l, u, v):
    gw = gh * 2 // 3
    for i, c in enumerate(str(val)):
        g, x0 = tbl[int(c)], x + i * (gw + gw // 5)
        for yy in range(gh):
            for xx in range(gw):
                if g[(yy * 18 // gh) * 12 + xx * 12 // gw] > 127:  # nearest-neighbour scale
                    p.put(x0 + xx, y + yy, l, u, v)


def warning(p, tbl, cx, top, d, limit, dist, touching=True):
    r = d / 2
    cy = top + r
    for y in range(int(top) - 1, int(top + d) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            q = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            if q <= r * 0.82:
                p.put(x, y, 236, 128, 128)   # the white disc
            elif q <= r:
                p.put(x, y, 98, 100, 222)    # the red ring
    text(p, tbl, int(cx - r * 0.42), int(top + d * 0.5), int(d * 0.3), limit, 20, 128, 128)
    bt, bh = int(top + d * (0.83 if touching else 1.05)), int(d * 0.36)
    for y in range(bt, bt + bh):
        for x in range(int(cx - r), int(cx + r)):
            p.put(x, y, 98, 100, 222)
    text(p, tbl, int(cx - r * 0.7), bt + int(bh * 0.2), int(bh * 0.55), dist, 250, 128, 128)


class ScreenCam(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang'):
            raise unittest.SkipTest('clang not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='wv-scam-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run(['clang', '-O1', '-w', '-I', str(HERE), '-o', str(cls.exe), str(d / 'h.c')], check=True)
        cls.tbl = digits_table()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_pic(self, p):
        f = Path(self.tmp.name) / 'p.yuv'
        f.write_bytes(p.bytes())
        out = subprocess.run([str(self.exe), str(p.w), str(p.h), str(p.ys), str(f)], capture_output=True, text=True, check=True).stdout
        return [tuple(int(v) for v in l.split()) for l in out.splitlines()]

    def test_full_screen_warning(self):
        p = Pic(1180, 480, 1248)
        warning(p, self.tbl, 1069, 104, 94, 30, 231)
        got = self.run_pic(p)
        self.assertEqual([(g[0], g[1]) for g in got], [(30, 231)])

    def test_box_apart_and_smaller(self):  # a dashboard tile: smaller, elsewhere, the box apart
        p = Pic(1180, 480, 1180)
        warning(p, self.tbl, 400, 200, 70, 60, 94, touching=False)
        self.assertEqual([(g[0], g[1]) for g in self.run_pic(p)], [(60, 94)])

    def test_icon_without_box_and_empty(self):
        p = Pic(1180, 480, 1248)
        self.assertEqual(self.run_pic(p), [])
        for y in range(230, 271):
            for x in range(240, 281):
                q = ((x - 260) ** 2 + (y - 250) ** 2) ** 0.5
                if q <= 18:
                    p.put(x, y, 236 if q < 14 else 98, 128 if q < 14 else 100, 128 if q < 14 else 222)
        self.assertEqual(self.run_pic(p), [])

    def test_many_red_specks_before_it(self):  # 1.0.30: a congested road's red specks (above and left of it) take no slots
        p = Pic(1180, 480, 1248)
        for i in range(700):
            x, y = 4 + (i % 70) * 12, 4 + (i // 70) * 8
            for dy in range(2):
                for dx in range(2):
                    p.put(x + dx, y + dy, 98, 100, 222)
        warning(p, self.tbl, 1069, 104, 94, 50, 300)
        self.assertEqual([(g[0], g[1]) for g in self.run_pic(p)], [(50, 300)])

    def test_average_over_the_ring_makes_a_section(self):
        # 1.2.2 (car 1/1, TMAP at night): inside a section the ring stood 76 px lower, under the average's panel, and the word
        # in the ring was not read -> a plain camera on the HUD. A readable average over the ring makes it a section.
        for colour, name in (((200, 45, 150), 'yellow'),):
            p = Pic(1180, 480, 1180)
            for y in range(20, 96):                      # the dark panel over the ring
                for x in range(1002, 1106):
                    p.put(x, y, 30, 128, 128)
            text(p, self.tbl, 1026, 44, 36, 76, *colour)
            warning(p, self.tbl, 1054, 100, 104, 80, 490)
            got = self.run_pic(p)
            self.assertEqual([(g[0], g[1], g[5], g[6]) for g in got], [(80, 490, 3, 76)], name)

    def test_plain_warning_stays_plain(self):  # nothing over the ring, or a clock-like "0:41" (time left before a section),
        # or the car's own speed in red over the ring (KakaoNavi and Naver Map when speeding: recordings 12/26, 12/27, 12/28)
        p = Pic(1180, 480, 1180)
        text(p, self.tbl, 1026, 44, 36, 66, 110, 100, 215)
        warning(p, self.tbl, 1054, 100, 104, 60, 413)
        self.assertEqual([(g[0], g[1], g[5], g[6]) for g in self.run_pic(p)], [(60, 413, 0, -1)])
        p = Pic(1180, 480, 1180)
        warning(p, self.tbl, 1054, 100, 104, 80, 490)
        self.assertEqual([(g[0], g[1], g[5], g[6]) for g in self.run_pic(p)], [(80, 490, 0, -1)])
        p = Pic(1180, 480, 1180)
        text(p, self.tbl, 1016, 24, 26, 0, 200, 45, 150)
        for y in (31, 32, 33, 41, 42, 43):               # the colon
            for x in range(1040, 1043):
                p.put(x, y, 200, 45, 150)
        text(p, self.tbl, 1050, 24, 26, 41, 200, 45, 150)
        warning(p, self.tbl, 1054, 100, 104, 80, 490)
        self.assertEqual([(g[0], g[1], g[5], g[6]) for g in self.run_pic(p)], [(80, 490, 0, -1)])

    def test_not_a_limit(self):  # 35 is no Korean limit: dropped
        p = Pic(1180, 480, 1180)
        warning(p, self.tbl, 700, 100, 94, 35, 100)
        self.assertEqual(self.run_pic(p), [])


if __name__ == '__main__':
    unittest.main()
