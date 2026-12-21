#!/usr/bin/env python3
"""0.2.0-beta.17: the HMI's climate and driving-mode readers (v2/patch20.py HUD_RX) fed the bytes of the car's MOST capture (12/16,
MINI F5x): the files mm-ipod reads. Native, no 2.0 tree.

    python3 v2/test_hmi_rx.py
"""
import importlib.util
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('patch20', os.path.join(HERE, 'patch20.py'))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

STUBS = r'''
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned u32;
volatile u16 g_self, g_amHost;  // hud.h's (beta.61)
static unsigned g_now = 1000;
static unsigned nowMs() { return g_now; }
static void logLine(const char *s) { fprintf(stderr, "%s\n", s); }
static void (*g_log)(const char *) = logLine;
#include <dlfcn.h>
#include <pthread.h>
static int wvTestThread(int *, const void *, void *(*f)(void *), void *a) { pthread_t p; return pthread_create(&p, 0, f, a); }
#define pthread_create wvTestThread
static bool wvMostGet(u16, u8, u8, u16) { return false; }
static bool wvMostSet(u16, u8, u8, u16, const u8 *, u32) { return false; }  // beta.32
static bool wvHudCall(u16, const u8 *, u32) { return false; }  // 1.0.13
static bool wvIsMini6wa() { return false; }
static u16 wvHudHost() { return 0; }
'''

MAIN = r'''
static void feed(const char *hex, void (*f)(const u8 *, u32)) {
  u8 b[64]; u32 n = 0;
  for (const char *p = hex; p[0] && p[1]; ) { unsigned v; sscanf(p, "%2x", &v); b[n++] = (u8)v; p += 2; while (*p == ' ') p++; }
  f(b, n);
}
static void drv(const u8 *d, u32 n) { wvModeSeen(d, n); }
static void gear(const u8 *d, u32 n) { wvGearSeen(d, n); }
static void cl0(const u8 *d, u32 n) { wvClimSeen(false, d, n); }
static void cl1(const u8 *d, u32 n) { wvClimSeen(true, d, n); }
static void show(const char *f) { char b[128] = {0}; FILE *x = fopen(f, "r"); if (x) { fgets(b, sizeof b, x); fclose(x); } printf("%s", b); }
int main() {
  wvDriveTick(); show(CLIM);                                    // the baseline
  feed("00 00 00 00 64 32 03 07 03 00 34", cl0); show(CLIM);    // driver 26 (half degrees, beta.18), AUTO off, fan 1
  feed("00 00 00 00 64 32 03 07 03 00 34", cl0); show(CLIM);    // the same: no new seq
  feed("00 00 06 37 63 32 03 07 03 00 34", cl0); show(CLIM);    // only the ramping bytes: no new seq
  feed("00 00 14 37 57 32 03 07 03 00 36", cl0); show(CLIM);    // 27
  feed("00 00 ff ff ff ff 03 3f 03 00 2e", cl1); show(CLIM);    // passenger 23
  feed("00 00 2d 37 14 32 03 07 03 01 38", cl0); show(CLIM);    // 28, AUTO on
  feed("00 00 2d 37 14 32 03 07 0c 00 38", cl0); show(CLIM);    // AUTO off, fan 4
  feed("03 04 01 01", drv); show(DRV);
  feed("04 01 01 01", drv); show(DRV);
  g_now += 300; wvDriveTick(); show(DRV);                       // not yet 500 ms
  g_now += 300; wvDriveTick(); show(DRV);                       // again
  feed("07 04 01 01", drv); show(DRV);
  feed("03", gear); show(DRV);                                  // beta.35: P (raw 3) at once
  feed("03", gear); show(DRV);                                  // the same: no new seq
  feed("02", gear); show(DRV);                                  // R
  feed("00", gear); show(DRV);                                  // 0 says nothing: kept
  return 0;
}
'''


class HmiRx(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp(prefix='wv-hmi-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]          # the readers, not the capture
        code = code.replace('"/dev/shmem/carplaymenu-climate"', '"%s/clim"' % d).replace('"/dev/shmem/carplaymenu-drive"', '"%s/drv"' % d)
        code = code.replace('"/dev/shmem/carplaymenu-pos"', '"%s/pos"' % d).replace('"/dev/shmem/carplaymenu-gps"', '"%s/gps"' % d)
        src = STUBS + code + MAIN.replace('CLIM', '"%s/clim"' % d).replace('DRV', '"%s/drv"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write(src)
        subprocess.run(['c++', '-w', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp')], check=True)
        cls.out = subprocess.run([os.path.join(d, 't')], check=True, capture_output=True, text=True).stdout.splitlines()

    def test_climate(self):
        o = self.out
        self.assertEqual(o[0], 'clim1 1 -1 -1 -1 -1 -1 -1 -1 -1')
        self.assertEqual(o[1], 'clim1 2 260 -1 -1 0 1 -1 -1 -1')
        self.assertEqual(o[2], o[1])
        self.assertEqual(o[3], o[1])
        self.assertEqual(o[4], 'clim1 3 270 -1 -1 0 1 -1 -1 -1')
        self.assertEqual(o[5], 'clim1 4 270 230 -1 0 1 -1 -1 -1')
        self.assertEqual(o[6], 'clim1 5 280 230 -1 1 1 -1 -1 -1')
        self.assertEqual(o[7], 'clim1 6 280 230 -1 0 4 -1 -1 -1')

    def test_drive(self):
        o = self.out
        self.assertEqual(o[8], 'drv1 1 0 0 0 0')
        self.assertEqual(o[9], 'drv1 2 1 0 0 0')
        self.assertEqual(o[10], o[9])
        self.assertEqual(o[11], 'drv1 3 1 0 0 0')
        self.assertEqual(o[12], 'drv1 4 2 0 0 0')

    def test_gear(self):  # beta.35: 05/00 228's raw byte as the fourth field
        o = self.out
        self.assertEqual(o[13], 'drv1 5 2 0 3 0')
        self.assertEqual(o[14], o[13])
        self.assertEqual(o[15], 'drv1 6 2 0 2 0')
        self.assertEqual(o[16], o[15])


if __name__ == '__main__':
    unittest.main(verbosity=2)
