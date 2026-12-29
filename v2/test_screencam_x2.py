#!/usr/bin/env python3
"""1.1.44: v2/screencam.h on the BMW X2's 10.25" screen (CarPlay 1440x540, real drive 2026-12-29) and Naver Map's yellow labels.

  - the X2's frames are wider than SC_MAXW (1280): the finder used to drop every one; the work buffers are sized by area, so a
    1440x540 picture (fewer pixels than 1280x720) is read: Naver "30 / 282m / 과속단속" -> 30 km/h, 282 m, a plain camera (kind 0);
  - a speed-limit sign (20) on the map is not a warning;
  - real Naver labels from MINI drives (1180x480): 구간단속 50 / 80, 신호과속 60, 과속단속 50 on the day map;
  - Naver's four-glyph labels: 과속단속 (plain) and 구간단속 (section) are as wide as each other: told apart by where the first tall
    stroke stands (과's ㅏ early, 구간's late; one unbroken run: 구's column under ㄱ stacks three short pieces); 신호과속 reads like 과속단속 (its traffic light in the ring decides). Labels rendered
    with Noto Sans CJK KR Regular / Medium / Bold at 12-22 px (testdata/naver-labels.bin.gz, no fonts needed here).

    python3 v2/test_screencam_x2.py
"""
import gzip
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / 'testdata'

FIND = r'''
#include <stdio.h>
#include <stdlib.h>
#include "screencam.h"
int main(int argc, char **argv) {
  int w = atoi(argv[1]), h = atoi(argv[2]), ys = w;
  FILE *f = fopen(argv[3], "rb");
  size_t n = (size_t)ys * h * 3 / 2;
  unsigned char *b = malloc(n);
  if (!f || fread(b, 1, n, f) != n) return 2;
  static struct sc_work k;
  struct sc_warn o[4];
  int c = sc_find(b, b + (size_t)ys * h, b + (size_t)ys * h + (size_t)(ys / 2) * (h / 2), w, h, ys, ys / 2, &k, o, 9000);
  for (int i = 0; i < c; i++) printf("%d %d %d\n", o[i].limit, o[i].dist, o[i].kind);
  return 0;
}
'''

LABEL = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "screencam.h"
int main(int argc, char **argv) {
  FILE *f = fopen(argv[1], "rb");
  char tag[32];
  int w, h;
  static struct sc_work k;
  while (f && fscanf(f, "%31s %d %d", tag, &w, &h) == 3) {
    fgetc(f);
    unsigned char *Y = malloc((size_t)w * h), *U = malloc((size_t)w * h / 4), *V = malloc((size_t)w * h / 4);
    if (fread(Y, 1, (size_t)w * h, f) != (size_t)w * h) return 2;
    memset(U, 50, (size_t)w * h / 4);
    memset(V, 160, (size_t)w * h / 4);
    printf("%s %d %d\n", tag, h, sc_label_kind(Y, U, V, w, h, w, w / 2, &k, 0, 0, w, h));
    free(Y), free(U), free(V);
  }
  return 0;
}
'''


class X2Screen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = {}
        for name, src in (('find', FIND), ('label', LABEL)):
            p = Path(cls.tmp.name) / (name + '.c')
            p.write_text(src)
            cls.exe[name] = Path(cls.tmp.name) / name
            subprocess.run([cc, '-O2', '-w', '-I', str(HERE), '-o', str(cls.exe[name]), str(p)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def unzip(self, name):
        p = Path(self.tmp.name) / name.replace('.gz', '')
        p.write_bytes(gzip.open(DATA / name).read())
        return p

    def reads(self, name, w=1440, h=540):
        out = subprocess.run([str(self.exe['find']), str(w), str(h), str(self.unzip(name))], capture_output=True, text=True, check=True)
        return [tuple(map(int, l.split())) for l in out.stdout.split('\n') if l.strip()]

    def test_naver_speed_camera_1440(self):
        r = self.reads('x2-naver-speed30.yuv.gz')
        self.assertEqual(len(r), 1, r)
        self.assertEqual(r[0][0], 30)
        self.assertEqual(r[0][1], 282)
        self.assertEqual(r[0][2], 0, '과속단속 is a plain camera, not a section')

    def test_speed_limit_sign_is_no_warning(self):
        self.assertEqual(self.reads('x2-limit20-sign.yuv.gz'), [])

    def test_naver_real_labels_1180(self):
        # real MINI drives (1180x480): 구간단속 50 / 80 stay sections, 신호과속 60 stays a signal camera, 과속단속 50 (day map) is plain
        for name, want in (('naver-section80.yuv.gz', (80, 337, 3)), ('naver-section50.yuv.gz', (50, 339, 3)),
                           ('naver-signal60.yuv.gz', (60, 268, 5)), ('naver-speed50-day.yuv.gz', (50, 357, 0))):
            with self.subTest(name):
                self.assertEqual(self.reads(name, 1180, 480), [want])

    def test_naver_labels(self):
        out = subprocess.run([str(self.exe['label']), str(self.unzip('naver-labels.bin.gz'))], capture_output=True, text=True, check=True)
        # SC_LABEL_SPEED 7 / SC_LABEL_FOUR 6; 신호과속 either way: the ring's traffic light makes it a signal camera (kind 5)
        want = {'speed': (7,), 'signal': (6, 7), 'section': (6,)}
        rows = [l.split() for l in out.stdout.split('\n') if l.strip()]
        self.assertEqual(len(rows), 36)
        bad = [r for r in rows if int(r[2]) not in want[r[0]]]
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
