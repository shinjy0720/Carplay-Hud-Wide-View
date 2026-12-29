#!/usr/bin/env python3
"""1.1.38: v2/screencam.h on real screen frames from testers' drives (2026-12-29, 부산).

TMAP full-screen daytime (CarPlay) and the Android Auto parking/PDC view (1280x480).

Unlike test_screencam.py (synthetic warnings), these are decoded CarPlay keyframes kept from a real drive, stored gzipped as I420
(1180 x 480). They guard the two behaviours that drive showed:
  - a 후면단속 (rear) 50 camera is read as a 50 km/h camera (kind 4);
  - a 과속방지턱 (speed bump) warning — an orange triangle, not a round red ring — is NOT read (no false camera).

    python3 v2/test_screencam_tmap.py
"""
import gzip
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / 'testdata'
W, H, YS = 1180, 480, 1180

HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include "screencam.h"
int main(int argc, char **argv) {
  int w = atoi(argv[1]), h = atoi(argv[2]), ys = atoi(argv[3]);
  FILE *f = fopen(argv[4], "rb");
  size_t n = (size_t)ys * h + 2 * (size_t)(ys / 2) * (h / 2);
  unsigned char *b = malloc(n);
  if (!f || fread(b, 1, n, f) != n) return 2;
  static struct sc_work k;
  struct sc_warn o[4];
  int c = sc_find(b, b + (size_t)ys * h, b + (size_t)ys * h + (size_t)(ys / 2) * (h / 2), w, h, ys, ys / 2, &k, o, 9000);
  for (int i = 0; i < c; i++) printf("%d %d %d\n", o[i].limit, o[i].dist, o[i].kind);
  return 0;
}
'''


class TmapDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory()
        src = Path(cls.tmp.name) / 'h.c'
        src.write_text(HARNESS)
        cls.exe = Path(cls.tmp.name) / 'h'
        subprocess.run([cc, '-O2', '-w', '-I', str(HERE), '-o', str(cls.exe), str(src)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def reads(self, name, w=W):
        raw = gzip.decompress((DATA / name).read_bytes())
        self.assertEqual(len(raw), w * H + 2 * (w // 2) * (H // 2), name + ': wrong frame size')
        p = Path(self.tmp.name) / 'p.yuv'
        p.write_bytes(raw)
        out = subprocess.run([str(self.exe), str(w), str(H), str(w), str(p)], capture_output=True, text=True, check=True).stdout
        return [[int(v) for v in line.split()] for line in out.split('\n') if line.strip()]

    def test_rear_50_camera_is_read(self):
        # the round red ring with the camera icon, "후면단속", "통과중" — a real 50 rear camera
        r = self.reads('tmap-day-rear50.yuv.gz')
        self.assertTrue(any(lim == 50 for lim, _, _ in r), 'the rear 50 camera was not read (%r)' % r)
        self.assertTrue(any(lim == 50 and kind == 4 for lim, _, kind in r), 'the 50 camera was not read as rear (kind 4) (%r)' % r)

    def test_aa_parking_view_is_not_read(self):
        # the Android Auto / iDrive parking view (PDC): coloured sensor arcs, a top-down car — not a camera, must give nothing
        for name in ('aa-parking-pdc-1.yuv.gz', 'aa-parking-pdc-2.yuv.gz'):
            self.assertEqual(self.reads(name, 1280), [], name + ': the parking view was read as a camera')

    def test_speed_bump_triangle_is_not_read(self):
        # an orange triangle (과속방지턱) with a red distance box — not a camera, must give nothing
        for name in ('tmap-day-bump-37m.yuv.gz', 'tmap-day-bump-12m.yuv.gz'):
            self.assertEqual(self.reads(name), [], name + ': a speed-bump triangle was read as a camera')


if __name__ == '__main__':
    unittest.main()
