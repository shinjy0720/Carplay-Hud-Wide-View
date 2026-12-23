#!/usr/bin/env python3
"""0.2.0-beta.60: the diagnostic probe through the head unit's MOST diagnosis tunnel (v2/hud_rx.inc wvTunAsk22, wvMpMap) when no
gateway answers on 6801 (nothing listens on 127.0.0.1:6801 here). A fake MOST ring in the stubs: node 1002 answers the map with
05.00 06.f0 c0.01; a Set of 06.f0 050 is answered as the tunnel does (71 01 0f 0b <ecu> <len> <answer>); the GWS (5e) is 'still
working' first, then answers its lever position, which changes later (a change line); the IHKA (78) refuses (7f 22 31); the SZL (02)
never answers (left out after three); 05/00 229 (DrivingCondition) answers and changes too.

    python3 v2/test_tunnel.py
"""
import os
import subprocess
import tempfile
import unittest

from test_hmi_rx import P
from test_rpm import STUBS

RING = r'''
#ifndef TUN_NODE
#define TUN_NODE 0x1002
#endif
void wvDiagMost(u32 src, u8 fb, u8 inst, u16 fkt, u8 op, const u8 *d, u32 n);
static const char *g_testFlag;
static int g_testSets, g_testBadSets;
static bool flagOn() { return access(g_testFlag, 0) == 0; }
static bool wvMostGet(u16 dst, u8 fb, u8 inst, u16 fkt) {
  if (fb == 0x05 && fkt == 0x229 && dst == TUN_NODE) {
    u8 v[2] = { 0x01, (u8)(flagOn() ? 0x22 : 0x11) };
    wvDiagMost(TUN_NODE, 0x05, 0, 0x229, 0xC, v, 2);
  }
  return true;
}
static void report(u8 ecu, const u8 *a, u32 an) {
  u8 r[80] = { 0xf0, 0x63, 0x71, 0x01, 0x0f, 0x0b, ecu, 0, (u8)an };
  memcpy(r + 9, a, an);
  wvDiagMost(TUN_NODE, 0x06, 0xf0, 0x050, 0xC, r, 9 + an);
}
static bool wvMostSet(u16 dst, u8 fb, u8 inst, u16 fkt, const u8 *d, u32 n) {
  if (fb != 0x06 || inst != 0xf0 || fkt != 0x050)
    return false;
  g_testSets++;
  if (dst != TUN_NODE)
    return true;  // no tunnel on that node: nothing comes back
  if ( n != 12 || d[0] != 0x63 || d[1] != 0xf0 || d[2] != 0x31 || d[3] != 0x01 || d[4] != 0x0f || d[5] != 0x0b ||
      d[7] != 0 || d[8] != 3 || d[9] != 0x22)
    g_testBadSets++;
  u8 ecu = d[6], hi = d[10], lo = d[11];
  if (ecu == 0x02)
    return true;  // the SZL: silent
  if (ecu == 0x5e && hi == 0xd5 && lo == 0xad) {
    u8 busy[5] = { 0xf0, 0x63, 0x7f, 0x31, 0x78 };
    wvDiagMost(TUN_NODE, 0x06, 0xf0, 0x050, 0xC, busy, 5);  // the tunnel still working
    bool tap = access(FLAG2 "l", 0) == 0 && access(FLAG2 "t", 0) == 0;  // beta.66: a tap of the lever (07 M+)
    u8 a[4] = { 0x62, 0xd5, 0xad, (u8)(tap ? 7 : flagOn() ? 2 : 1) };
    report(ecu, a, 4);
    return true;
  }
  if (ecu == 0x40 && hi == 0xf1 && lo == 0x90) {
    u8 a[8] = { 0x62, 0xf1, 0x90, 'W', 'M', 'W', 'X', 'R' };
    report(ecu, a, 8);
    return true;
  }
  if (ecu == 0x18 && hi == 0x40 && lo == 0x1d && access(FLAG2 "l", 0) == 0) {  // beta.66: an EGS without 401d
    u8 no[3] = { 0x7f, 0x22, 0x31 };
    report(ecu, no, 3);
    return true;
  }
  if (ecu == 0x18 && hi == 0x40 && (lo == 0x1d || lo == 0x25)) {  // beta.62: EGS, the S/M gate and S (02) / M (00)
    bool m = access(FLAG2, 0) == 0;
    bool tap = access(FLAG2 "t", 0) == 0;  // beta.63: the lever being tapped: 401d c0
    u8 a[4] = { 0x62, hi, lo, (u8)(lo == 0x1d ? (flagOn() ? (tap ? 0xC0 : 0x80) : 0x00) : (m ? 0x00 : 0x02)) };
    report(ecu, a, 4);
    return true;
  }
  if (ecu == 0x40 && hi == 0xd0 && lo == 0x74 && access(FLAG2 "l", 0) == 0) {  // beta.67: that car has none (7f 22 22)
    u8 no[3] = { 0x7f, 0x22, 0x22 };
    report(ecu, no, 3);
    return true;
  }
  if (ecu == 0x40 && hi == 0xd0 && lo == 0x74) {  // beta.63: the steering wheel heating (1.0.18: flag2h2 = on as 02)
    bool on = access(FLAG2 "h", 0) == 0;
    u8 lv = access(FLAG2 "h2", 0) == 0 ? 2 : (u8)on;
    u8 a[8] = { 0x62, 0xd0, 0x74, lv, lv, 0xff, 0xff, 0x01 };
    report(ecu, a, 8);
    return true;
  }
  u8 no[3] = { 0x7f, 0x22, 0x31 };
  report(ecu, no, 3);
  return true;
}
'''

MAIN = r'''
int main() {
  g_wvGateway = "127.0.0.1";
#ifndef NO_MAP  // beta.67: the registry (the HMI's, hud.h) names 1002's FBlocks (the 01/00 000 sweep is gone)
  wvRegSeen(0x1002, 0x0500), wvRegSeen(0x1002, 0x06F0), wvRegSeen(0x1002, 0xC001);
#endif
#ifdef VEH_SRC
  g_wvVehSrc = VEH_SRC;
#endif
  g_testFlag = FLAG;
  g_wvDiagChkMs = 1;
  FILE *s = fopen(SW, "w"); fclose(s);
  for (int i = 0; i < 3000 && !strstr(rd(), "first round done"); i++) { wvDiagTick(); usleep(100000); }
  FILE *f = fopen(FLAG, "w"); fclose(f);                         // the lever into the M/S gate
  for (int i = 0; i < 200 && !(strstr(rd(), "change ecu 5e d5ad") && strstr(rd(), "change most 1002 05.00 229")); i++) {
    wvDiagTick(); usleep(100000);
  }
  unlink(SW);
  for (int i = 0; i < 60 && !strstr(rd(), "diag probe: off"); i++) { wvDiagTick(); usleep(100000); }
  fprintf(stderr, "sets %d bad %d\n", g_testSets, g_testBadSets);
  return g_testBadSets ? 2 : 0;
}
'''


# beta.62: the gear's S / M (wvSmThread): the tunnel's node from the registry, a forward gear in, then the lever into the S/M gate (S),
# then M (4025 00), then out again; the drive file's fifth field 0 / 1 / 2 / 0, and nothing in the probe's record
MAIN_SM = r'''
static int smNow() {
  char b[80] = { 0 }; FILE *x = fopen(DRIVE, "r"); if (!x) return -1; size_t k = fread(b, 1, sizeof b - 1, x); fclose(x); b[k] = 0;
  unsigned a, c, e, g, sm; int mo;
  return sscanf(b, "drv1 %u %d %u %u %u", &a, &mo, &e, &g, &sm) == 5 ? (int)sm : -1;
}
static int wheelNow() {
  char b[120] = { 0 }; FILE *x = fopen(CLIM, "r"); if (!x) return -9; size_t k = fread(b, 1, sizeof b - 1, x); fclose(x); b[k] = 0;
  unsigned q; int c[8];
  return sscanf(b, "clim1 %u %d %d %d %d %d %d %d %d", &q, c, c + 1, c + 2, c + 3, c + 4, c + 5, c + 6, c + 7) == 9 ? c[7] : -9;
}
static bool waitWheel(int want) {
  for (int i = 0; i < 60; i++) { if (wheelNow() == want) return true; usleep(100000); }
  return false;
}
static bool waitSm(int want) {
  for (int i = 0; i < 60; i++) { if (smNow() == want) return true; usleep(100000); }
  return false;
}
int main() {
  g_testFlag = FLAG;
  wvRegSeen(TUN_NODE, 0x06F0);
  g_wvVehSrc = 0x5000;
  g_wvGear = 5;  // the first gear
  wvSmStart();
  wvDriveWrite();
  usleep(1500000);
  if (smNow() != 0) return 3;                                     // D: neither
  FILE *f = fopen(FLAG, "w"); fclose(f);
  if (!waitSm(1)) return 4;                                       // S
  f = fopen(FLAG2, "w"); fclose(f);
  if (!waitSm(2)) return 5;                                       // M
  unlink(FLAG2);
  if (!waitSm(1)) return 7;                                       // S again
  f = fopen(FLAG2 "t", "w"); fclose(f);
  if (!waitSm(2)) return 8;                                       // beta.63: a tap of the lever (401d c0): M
  unlink(FLAG2 "t");
  f = fopen(FLAG2 "h", "w"); fclose(f);
  if (!waitWheel(1)) return 9;                                    // beta.63: the steering wheel heating on
  unlink(FLAG2 "h");
  if (!waitWheel(0)) return 10;                                   // and off
  unlink(FLAG);
  if (!waitSm(0)) return 6;                                       // back in D
  fprintf(stderr, "sets %d bad %d\n", g_testSets, g_testBadSets);
  return g_testBadSets ? 2 : 0;
}
'''


MAIN_LV = r'''
static int wheelNow() {
  char b[120] = { 0 }; FILE *x = fopen(CLIM, "r"); if (!x) return -9; size_t k = fread(b, 1, sizeof b - 1, x); fclose(x); b[k] = 0;
  unsigned q; int c[8];
  return sscanf(b, "clim1 %u %d %d %d %d %d %d %d %d", &q, c, c + 1, c + 2, c + 3, c + 4, c + 5, c + 6, c + 7) == 9 ? c[7] : -9;
}
static int smNow() {
  char b[80] = { 0 }; FILE *x = fopen(DRIVE, "r"); if (!x) return -1; size_t k = fread(b, 1, sizeof b - 1, x); fclose(x); b[k] = 0;
  unsigned a, e, g, sm; int mo;
  return sscanf(b, "drv1 %u %d %u %u %u", &a, &mo, &e, &g, &sm) == 5 ? (int)sm : -1;
}
static bool waitSm(int want) {
  for (int i = 0; i < 60; i++) { if (smNow() == want) return true; usleep(100000); }
  return false;
}
int main() {
  g_testFlag = FLAG;
  FILE *f = fopen(FLAG2 "l", "w"); fclose(f);                     // beta.66: an EGS without 401d
  wvRegSeen(TUN_NODE, 0x06F0);
  g_wvVehSrc = 0x5000;
  g_wvGear = 5;
  wvSmStart();
  wvDriveWrite();
  usleep(1500000);
  if (smNow() != 0) return 3;                                     // D
  f = fopen(FLAG, "w"); fclose(f);
  if (!waitSm(1)) return 4;                                       // the lever in the S/M gate: S
  f = fopen(FLAG2 "t", "w"); fclose(f);
  usleep(400000);                                                 // a tap (0.4 s)
  unlink(FLAG2 "t");
  if (!waitSm(2)) return 5;                                       // M, and it stays
  usleep(1500000);
  if (smNow() != 2) return 6;
  unlink(FLAG);
  if (!waitSm(0)) return 7;                                       // out of the gate
  f = fopen(FLAG, "w"); fclose(f);
  if (!waitSm(1)) return 8;                                       // in again: S (the M forgotten)
  usleep(4500000);                                                // beta.67: the wheel heating asked three times (every 2 s)
  unlink(FLAG2 "l");                                              // 1.0.18: the BDC answers later (off first: the first answer
  usleep(6000000);                                                //   is kept, not shown), asked again after the back-off (3 s)
  f = fopen(FLAG2 "h2", "w"); fclose(f);                          // then on, as 02
  for (int i = 0; i < 80 && wheelNow() != 1; i++) usleep(100000);
  if (wheelNow() != 1) return 9;
  return g_testBadSets ? 2 : 0;
}
'''


class Tunnel(unittest.TestCase):
    def test_gear_from_the_lever(self):  # beta.66: no 401d (the car without paddles 12/18)
        d = tempfile.mkdtemp(prefix='wv-lv-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        code = code.replace('"/dev/shmem/carplaymenu-diag.log"', '"%s/diag.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/hud_gear_off"', '"%s/gear_off"' % d)
        stubs = STUBS[:STUBS.index('// beta.24: the HMI')] + RING.replace('FLAG2', '"%s/flag2"' % d)
        main = MAIN_LV.replace('DRIVE', '"%s/drive"' % d).replace('CLIM', '"%s/climate"' % d).replace('FLAG2', '"%s/flag2"' % d).replace('FLAG', '"%s/flag"' % d)
        main = main.replace('"%s/flag"2' % d, '"%s/flag2"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write('#define WV_WHEEL_BACKOFF_MS 3000u\n' + stubs + code + main)
        subprocess.run(['c++', '-w', '-pthread', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        p = subprocess.run([os.path.join(d, 't')], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        self.assertIn('S/M: EGS 401d refused (31) three times: from the lever', p.stdout + p.stderr)
        self.assertIn('S/M: GWS d5ad 07', p.stdout + p.stderr)
        self.assertIn('BDC d074 refused (22) three times: asked again every 3 s', p.stdout + p.stderr)  # beta.67 / 1.0.18
        self.assertIn('BDC d074 answers again after', p.stdout + p.stderr)
        self.assertIn('steering wheel heating (BDC d074 02 02): on', p.stdout + p.stderr)       # 1.0.18: 02 = on

    def test_gear_s_and_m(self):
        d = tempfile.mkdtemp(prefix='wv-sm-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        code = code.replace('"/dev/shmem/carplaymenu-diag.log"', '"%s/diag.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/hud_gear_off"', '"%s/gear_off"' % d)
        stubs = STUBS[:STUBS.index('// beta.24: the HMI')] + RING.replace('FLAG2', '"%s/flag2"' % d)
        main = MAIN_SM.replace('DRIVE', '"%s/drive"' % d).replace('CLIM', '"%s/climate"' % d).replace('FLAG', '"%s/flag"' % d).replace('"%s/flag"2' % d, '"%s/flag2"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write(stubs + code + main)
        subprocess.run(['c++', '-w', '-pthread', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        p = subprocess.run([os.path.join(d, 't')], capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        self.assertIn('S/M: asked through the MOST tunnel (06.f0 at 1002)', p.stdout + p.stderr)
        diag = os.path.join(d, 'diag.log')
        self.assertFalse(os.path.exists(diag) and 'tx 0650' in open(diag).read())  # quiet: not in the probe's record

    def run_probe(self, defs):
        d = tempfile.mkdtemp(prefix='wv-tun-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        code = code.replace('"/dev/shmem/carplaymenu-diag.log"', '"%s/diag.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/diag_probe"', '"%s/sw"' % d)
        stubs = STUBS[:STUBS.index('// beta.24: the HMI')] + RING.replace('FLAG2', '"%s/flag2"' % d)
        rd = ('static const char *rd() { static char b[1 << 20]; b[0] = 0; FILE *x = fopen("%s/diag.log", "r"); '
              'if (x) { size_t k = fread(b, 1, sizeof b - 1, x); b[k] = 0; fclose(x); } return b; }\n' % d)
        main = MAIN.replace('SW', '"%s/sw"' % d).replace('FLAG', '"%s/flag"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write(stubs + code + rd + main)
        subprocess.run(['c++', '-w', '-pthread'] + defs + ['-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        p = subprocess.run([os.path.join(d, 't')], capture_output=True, text=True, timeout=500)
        log = open(os.path.join(d, 'diag.log')).read()
        self.assertEqual(p.returncode, 0, p.stderr[-2000:] + log[-3000:])
        return log

    def test_found_by_asking_the_tunnel(self):
        # beta.61 (the car 12/18): no node answers the map; the vehicle data's node (5000) has the tunnel
        log = self.run_probe(['-DNO_MAP', '-DTUN_NODE=0x5000', '-DVEH_SRC=0x5000'])
        self.assertIn('the registry: 0 entries; 06.f0 (the diagnosis tunnel) not listed', log)
        self.assertIn('diag probe: tunnel on node 5000? yes (the VIN)', log)
        self.assertIn('the MOST tunnel is at node 5000', log)
        self.assertIn('tunnel heard 5000 op c', log)
        self.assertIn('through the MOST tunnel (06.f0 at node 5000)', log)
        self.assertIn('change ecu 5e d5ad: 01 -> 02', log)

    def test_probe_through_the_tunnel(self):
        log = self.run_probe([])
        self.assertIn('registry 1002: 05.00 06.f0 c0.01', log)
        self.assertIn('06.f0 (the diagnosis tunnel) at 1002; vehicle data 05.00 at 1002; c0 at 1002', log)
        self.assertIn('through the MOST tunnel (06.f0 at node 1002)', log)
        self.assertIn('ecu 40 f190: 57 4d 57 58 52', log)                 # the VIN's first bytes through the tunnel
        self.assertIn('ecu 5e d5ad: 01  | GWS lever position', log)       # after 'still working'
        self.assertIn('ecu 78 d160: refused 31', log)
        self.assertIn('ecu 02: no answer three times: left out', log)
        self.assertIn('most 1002 05.00 229: 01 11', log)                  # DrivingCondition
        self.assertIn('change ecu 5e d5ad: 01 -> 02', log)
        self.assertIn('change most 1002 05.00 229: 01 11 -> 01 22', log)
        self.assertIn('  tx 0650 (12 bytes): 63 f0 31 01 0f 0b 40 00 03 22 f1 90', log)  # the raw tunnel request
        self.assertNotIn('gateway 127.0.0.1:6801 connected', log)
        self.assertEqual(log.count('diag probe: off'), 1)


if __name__ == '__main__':
    unittest.main()
