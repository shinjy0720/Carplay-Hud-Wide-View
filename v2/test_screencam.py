#!/usr/bin/env python3
"""1.0.28: v2/screencam.h (the speed camera warning read from a decoded CarPlay picture) on synthetic pictures.

A TMAP-style warning (red ring, white disc with black digits, red box with white digits) is drawn in I420 at two sizes and two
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

import numpy as np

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
  for (int i = 0; i < c; i++) printf("%d %d %d %d %d\n", o[i].limit, o[i].dist, o[i].x, o[i].y, o[i].w);
  return 0;
}
'''


def digits_table():
    t = (HERE / 'screencam_digits.h').read_text()
    rows = re.findall(r'\{([0-9 ,]+)\}', t)
    return [np.array([int(v) for v in r.split(',')], np.uint8).reshape(18, 12) for r in rows]


class Pic:
    """an I420 picture of a dark map (stride ys >= w, as OpenH264 gives)"""

    def __init__(self, w, h, ys):
        self.w, self.h, self.ys = w, h, ys
        self.Y = np.full((h, ys), 60, np.uint8)
        self.U = np.full((h // 2, ys // 2), 128, np.uint8)
        self.V = np.full((h // 2, ys // 2), 128, np.uint8)

    def fill(self, mask, y, u, v):  # mask: h x w bool (luma size)
        self.Y[:, :self.w][mask] = y
        cm = mask[0::2, 0::2]
        self.U[:, :self.w // 2][cm] = u
        self.V[:, :self.w // 2][cm] = v

    def text(self, digits, x, y, gh, val, tbl):
        gw = gh * 2 // 3
        for i, c in enumerate(str(val)):
            g = tbl[int(c)].astype(float) / 255
            big = g[(np.arange(gh) * 18) // gh][:, (np.arange(gw) * 12) // gw] > 0.5  # nearest-neighbour scale
            m = np.zeros((self.h, self.w), bool)
            m[y:y + gh, x + i * (gw + gw // 5):x + i * (gw + gw // 5) + gw] = big
            yield m

    def bytes(self):
        return self.Y.tobytes() + self.U.tobytes() + self.V.tobytes()


def warning(p, tbl, cx, top, d, limit, dist, touching=True):
    yy, xx = np.mgrid[0:p.h, 0:p.w]
    r = d / 2
    cy = top + r
    rr = np.hypot(xx - cx, yy - cy)
    p.fill(rr <= r, 236, 128, 128)                       # the white disc
    p.fill((rr <= r) & (rr >= r * 0.82), 98, 100, 222)    # the red ring
    for m in p.text(None, int(cx - r * 0.42), int(top + d * 0.5), int(d * 0.3), limit, tbl):
        p.fill(m, 20, 128, 128)                          # black limit digits
    bt = int(top + d * (0.83 if touching else 1.05))
    bh = int(d * 0.36)
    box = (xx >= cx - r) & (xx < cx + r) & (yy >= bt) & (yy < bt + bh)
    p.fill(box, 98, 100, 222)
    for m in p.text(None, int(cx - r * 0.7), bt + int(bh * 0.2), int(bh * 0.55), dist, tbl):
        p.fill(m, 250, 128, 128)                         # white distance digits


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
        yy, xx = np.mgrid[0:480, 0:1180]
        rr = np.hypot(xx - 260, yy - 250)
        p.fill(rr <= 18, 236, 128, 128)
        p.fill((rr <= 18) & (rr >= 14), 98, 100, 222)
        self.assertEqual(self.run_pic(p), [])

    def test_not_a_limit(self):  # 35 is no Korean limit: dropped
        p = Pic(1180, 480, 1180)
        warning(p, self.tbl, 700, 100, 94, 35, 100)
        self.assertEqual(self.run_pic(p), [])


if __name__ == '__main__':
    unittest.main()
