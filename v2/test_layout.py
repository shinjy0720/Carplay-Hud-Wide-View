#!/usr/bin/env python3
"""Wide View 0.2.0-beta.14 checks on the PC (no car, no 2.0 tree): device/wideview.h drawn natively, and rgwide.cpp's etaFromUnix.

    python3 device/gen_assets.py && python3 v2/test_layout.py

- car 12/16: the cluster's speed ("0 km/h") sits over the picture's x 0..30 under the divider: nothing of ours there in any row
- a name too long for its box scrolls inside the box (no "…"), and its end can be reached
- the arrival time: field 6 of a Korean iPhone is a number, so "HH:MM" is made from field 5 (Unix seconds) and hud_tz (KST default)
"""
import os
import re
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')

PROG = r'''
#include <stdio.h>
#include <string.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned u32; typedef int s32;
static u32 udiv(u32 a, u32 b) { return a / b; }
#define WV_CORE_ONLY
#define WV_ART 0
#include "wideview.h"
ETA_FN
static wv::View v;
static void route(const char *name) {
  memset(&v, 0, sizeof v);
  v.kind = wv::kLeft; strcpy(v.dNum, "5.2"); v.dUnit = "km"; strcpy(v.name, name);
  strcpy(v.eta, "1:12"); strcpy(v.remNum, "5.7"); strcpy(v.remUnit, "km");
  v.next = true; v.nKind = wv::kRight; strcpy(v.nNum, "401"); v.nUnit = "m"; strcpy(v.nName, "백제고분로7길");
}
// lit pixels in a rectangle
static int lit(int x0, int y0, int x1, int y1) {
  int n = 0;
  for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) if (wv::g_px[y * wv::W + x] & 0x7fff) n++;
  return n;
}
int main() {
  // 1. under the divider, x 0..30: empty in the next-turn, arrival, song, climate, rev-counter and no-route rows
  const char *rows[] = { "next", "arrive", "song", "climate", "tacho", "free" };
  for (int r = 0; r < 6; r++) {
    route("Main Street");
    if (r == 1) v.next = false;
    if (r == 2) strcpy(v.song, "IU - Love wins all");
    if (r == 3) { v.clim = true; v.climDT = 225; v.climPT = 225; v.climAc = 1; v.climAuto = 1; v.climFan = 7; v.climSeatL = 3; v.climSeatR = 3; v.climWheel = 1; }
    if (r == 4) { v.tacho = true; v.rpm = 70; }
    if (r == 5) { v.free = true; strcpy(v.road, "잠실동 · 올림픽로"); strcpy(v.drive, "0:12"); }
    wv::draw(v);
    printf("left %s %d %d\n", rows[r], lit(0, 89, wv::kRowX, wv::H), lit(wv::kRowX, 89, wv::W, wv::H));
  }
  // 1.0.18: the climate row's lit columns and each column's top / bottom (margins and gaps checked in Python)
  route("Main Street");
  v.clim = true; v.climDT = 220; v.climPT = 240; v.climAc = 1; v.climAuto = 1; v.climFan = 4; v.climSeatL = 3; v.climSeatR = 1; v.climWheel = 1;
  wv::draw(v);
  printf("climcols");
  for (int x = 0; x < wv::W; x++) {
    int t = -1, b = -1;
    for (int y = 89; y < wv::H; y++) if (wv::g_px[y * wv::W + x] & 0x7fff) { if (t < 0) t = y; b = y; }
    printf(" %d:%d", t, b);
  }
  printf("\n");
  // 2. a long name: scrolls in its box
  route("서울아산병원 아시아선수촌아파트 정문 올림픽공원 남문 방면");
  int over = wv::nameOver(v);
  wv::Box b = wv::topNameBox(v);
  int outside = 0, inside = 0;
  for (int s = 0; s <= over; s += 6) {
    v.nameScroll = s;
    wv::draw(v);
    outside += lit(b.x - 10, b.y - 14, b.x, b.y + 4);
    inside += lit(b.x, b.y - 14, b.x + b.w, b.y + 4) > 0;
  }
  printf("scroll %d %d %d %d\n", over, b.w, outside, inside);
  route("Main Street");
  printf("short %d\n", wv::nameOver(v));
  // 3. the arrival time from field 5
  char t[16];
  etaFromUnix(1797350400u, 540, t, sizeof t);   // 2026-12-15 16:00 UTC -> 1:00 KST
  printf("eta %s\n", t);
  etaFromUnix(1797350400u + 3 * 3600u + 59 * 60u, 540, t, sizeof t);
  printf("eta %s\n", t);
  etaFromUnix(1797350400u, -300, t, sizeof t);  // UTC-5
  printf("eta %s\n", t);
  etaFromUnix(0u, 540, t, sizeof t);
  printf("eta [%s]\n", t);
  return 0;
}
'''


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = open(os.path.join(HERE, 'rgwide.cpp'), encoding='utf-8').read()
        m = re.search(r'void etaFromUnix\(.*?\n}\n', src, re.S)
        prog = PROG.replace('ETA_FN', 'namespace wv { using wv::utoa; }\n' + m.group(0))
        d = tempfile.mkdtemp(prefix='wv-layout-')
        open(os.path.join(d, 't.cpp'), 'w', encoding='utf-8').write(prog)
        exe = os.path.join(d, 't')
        subprocess.run(['c++', '-std=c++11', '-w', '-I', os.path.join(ROOT, 'device'), '-o', exe, os.path.join(d, 't.cpp')], check=True)
        cls.out = subprocess.run([exe], check=True, capture_output=True, text=True).stdout.splitlines()

    def test_nothing_under_the_speed(self):
        for l in self.out:
            if l.startswith('left '):
                _, row, under, rest = l.split()
                self.assertEqual(int(under), 0, l)
                self.assertGreater(int(rest), 0, l)

    def test_long_name_scrolls_in_its_box(self):
        over, w, outside, inside = map(int, next(l for l in self.out if l.startswith('scroll')).split()[1:])
        self.assertGreater(over, 0)
        self.assertEqual(outside, 0)                     # never left of the box
        self.assertGreater(inside, 2)
        self.assertEqual(int(next(l for l in self.out if l.startswith('short')).split()[1]), 0)

    def test_arrival_time_from_field_5(self):
        etas = [l.split(' ', 1)[1] for l in self.out if l.startswith('eta')]
        self.assertEqual(etas, ['1:00', '4:59', '11:00', '[]'])

    def test_climate_row_even(self):  # 1.0.18 (the user 12/23): 3 blank columns at both ends, equal gaps, every part on one middle
        cols = [tuple(map(int, c.split(':'))) for c in next(l for l in self.out if l.startswith('climcols')).split()[1:]]
        parts = []
        for x, (t, _) in enumerate(cols):                          # lit columns; a blank run of 3 or less stays in one part
            if t < 0:
                continue
            if parts and x - parts[-1][1] <= 4:
                parts[-1] = (parts[-1][0], x)
            else:
                parts.append((x, x))
        self.assertEqual(len(parts), 7, parts)
        self.assertEqual(parts[0][0] - 30, 3)                       # after the speed's columns (kRowX 30)
        self.assertEqual(247 - parts[-1][1], 3)
        gaps = [parts[i][0] - parts[i - 1][1] - 1 for i in range(1, len(parts))]
        self.assertLessEqual(max(gaps) - min(gaps), 1, gaps)
        mids = [(min(cols[k][0] for k in range(a, b + 1) if cols[k][0] >= 0) + max(cols[k][1] for k in range(a, b + 1))) / 2
                for a, b in parts]
        self.assertLessEqual(max(mids) - min(mids), 0.5, mids)    # the wheel no longer 2 px high


if __name__ == '__main__':
    unittest.main(verbosity=2)
