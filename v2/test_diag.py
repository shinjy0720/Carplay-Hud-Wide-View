#!/usr/bin/env python3
"""0.2.0-beta.50: the diagnostic probe (v2/hud_rx.inc wvDiagThread, menu row diag_probe) against a fake HSFZ gateway on
127.0.0.1:6801: only 22 asked; the BDC (40) answers its VIN and the seat heating level, which changes later (a change line);
the IHKA (78) refuses everything (7f 22 31); the SZL (02) never answers (left out after three); the switch off stops it.

    python3 v2/test_diag.py
"""
import os
import subprocess
import tempfile
import time
import unittest

from test_hmi_rx import P
from test_rpm import STUBS, Gateway, frame


class DiagGateway(Gateway):
    def __init__(self):
        super().__init__()
        self.t0 = time.time()

    def serve(self, c):
        import socket
        import struct
        try:
            while True:
                h = c.recv(6, socket.MSG_WAITALL)
                if len(h) < 6:
                    return
                n, ctrl = struct.unpack('>IH', h)
                body = c.recv(n, socket.MSG_WAITALL) if n else b''
                if ctrl == 0x13:
                    continue
                self.requests.append(body)
                c.sendall(frame(2, body))
                ecu, sid = body[1], body[2]
                did = body[3] << 8 | body[4] if len(body) >= 5 else 0
                if ecu == 0x02:
                    continue                                               # the SZL: silent
                if ecu == 0x78:
                    c.sendall(frame(1, bytes([0x78, 0xf4, 0x7f, sid, 0x31])))
                    continue
                if ecu == 0x40 and did == 0xF190:
                    c.sendall(frame(1, bytes([0x40, 0xf4, 0x62, 0xf1, 0x90]) + b'WMWXR31000TEST123'))
                elif ecu == 0x40 and did == 0xD731:
                    lvl = 2 if os.path.exists(self.flag) else 0
                    c.sendall(frame(1, bytes([0x40, 0xf4, 0x7f, 0x22, 0x78])))   # pending first
                    c.sendall(frame(1, bytes([0x40, 0xf4, 0x62, 0xd7, 0x31, lvl])))
                elif ecu == 0x18 and did == 0x4024:
                    c.sendall(frame(1, bytes([0x18, 0xf4, 0x62, 0x40, 0x24, 0x05])))
                else:
                    c.sendall(frame(1, bytes([ecu, 0xf4, 0x7f, sid, 0x31])))
        except OSError:
            return


MAIN = r'''
int main() {
  g_wvGateway = "127.0.0.1";
  FILE *s = fopen(SW, "w"); fclose(s);
  wvDiagTick();                                                  // beta.53: a switch from before the start: removed, nothing run
  usleep(300000);
  if (access(SW, 0) == 0 || strstr(rd(), "diag probe: on")) { fprintf(stderr, "stale switch kept\n"); return 1; }
  g_wvDiagChkMs = 1;                                             // (the next tick at once)
  s = fopen(SW, "w"); fclose(s);
  for (int i = 0; i < 2400 && !strstr(rd(), "first round done"); i++) { wvDiagTick(); usleep(100000); }
  FILE *f = fopen(FLAG, "w"); fclose(f);                         // the seat heating goes to level 2
  for (int i = 0; i < 100 && !strstr(rd(), "change ecu 40 d731"); i++) { wvDiagTick(); usleep(100000); }
  unlink(SW);
  for (int i = 0; i < 60 && !strstr(rd(), "diag probe: off"); i++) { wvDiagTick(); usleep(100000); }
  return 0;
}
'''


class Diag(unittest.TestCase):
    def test_probe(self):
        d = tempfile.mkdtemp(prefix='wv-diag-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        code = code.replace('"/dev/shmem/carplaymenu-diag.log"', '"%s/diag.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/diag_probe"', '"%s/sw"' % d)
        rd = ('static const char *rd() { static char b[1 << 20]; b[0] = 0; FILE *x = fopen("%s/diag.log", "r"); '
              'if (x) { size_t k = fread(b, 1, sizeof b - 1, x); b[k] = 0; fclose(x); } return b; }\n' % d)
        main = MAIN.replace('SW', '"%s/sw"' % d).replace('FLAG', '"%s/flag"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write(STUBS + code + rd + main)
        subprocess.run(['c++', '-w', '-pthread', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        gw = DiagGateway()
        gw.flag = os.path.join(d, 'flag')
        gw.start()
        try:
            subprocess.run([os.path.join(d, 't')], check=True, capture_output=True, text=True, timeout=400)
        finally:
            gw.stop()
        log = open(os.path.join(d, 'diag.log')).read()
        self.assertIn('gateway 127.0.0.1:6801 connected', log)
        self.assertIn('ecu 40 f190: 57 4d 57', log)                       # the VIN's first bytes
        self.assertIn('ecu 40 d731: 00  | BDC seat heating driver', log)
        self.assertIn('ecu 78 d160: refused 31', log)
        self.assertIn('ecu 02: no answer three times: left out', log)
        self.assertIn('ecu 18 4024: 05', log)
        self.assertIn('change ecu 40 d731: 00 -> 02', log)
        self.assertEqual(len(__import__('re').findall(r'\d+ ecu 40 d731: 00 ', log)), 1, 'the named one not again in the range')
        self.assertIn('diag probe: off', log)
        self.assertIn("the cluster's MOST functions: 2816 asked", log)          # beta.59: Get only, E0/00 + E0/01 ranges
        self.assertEqual(log.count('diag probe: off'), 1)
        self.assertEqual(log.count('diag probe: on'), 1)
        watch = log.split('first round done')[1]
        self.assertNotIn('  rx ', watch)                                  # watching: no raw lines, the change lines only
        self.assertIn('  tx 0001 (5 bytes): f4 40 22 f1 90', log)            # the raw traffic
        self.assertIn('  rx 0002 (5 bytes): f4 40 22 f1 90', log)            # the gateway's acknowledgement
        self.assertIn('  rx 0001 (5 bytes): 40 f4 7f 22 78', log)            # pending
        self.assertNotIn('rx 0001 (5 bytes): 78 f4 7f 22 31 \n  tx 0001 (5 bytes): f4 78 22 d1 00', log)  # the ranges' refusals not shown
        self.assertTrue(all(r[2] == 0x22 for r in gw.requests if len(r) > 2), 'only 22 asked')
        szl = [r for r in gw.requests if r[1] == 0x02]
        self.assertLessEqual(len(szl), 3)                               # the silent SZL: three, then left out


if __name__ == '__main__':
    unittest.main()
