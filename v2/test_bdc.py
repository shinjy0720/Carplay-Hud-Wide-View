#!/usr/bin/env python3
"""1.0.11: 'BDC 코딩 읽기' (v2/hud_rx.inc wvBdcThread) through the head unit's MOST diagnosis tunnel, against the fake ring of
test_tunnel.py (node 1002 from the registry): the switch's own ranges are read, answers logged, 'no such identifier' (7f 22 31) left
out, a silent unit skipped after twelve, then 'bdc read: done' and the switch removed.

    python3 v2/test_bdc.py
"""
import os
import subprocess
import tempfile
import unittest

from test_hmi_rx import P
from test_rpm import STUBS
from test_tunnel import RING

MAIN = r'''
int main() {
  wvRegSeen(0x1002, 0x0500), wvRegSeen(0x1002, 0x06F0);
  g_testFlag = FLAG;
  wvBdcTick();                                   // the first tick: a switch left from before is removed
  FILE *s = fopen(SW, "w"); fputs("40 f18f f191\n40 d073 d075\n02 3000 3020\n", s); fclose(s);
  g_wvBdcChkMs = 1;
  for (int i = 0; i < 600 && !strstr(rd(), "bdc read: done"); i++) { g_wvBdcChkMs = 1; wvBdcTick(); usleep(100000); }
  for (int i = 0; i < 20 && g_wvBdcThread; i++) usleep(100000);
  return access(SW, 0) == 0 ? 3 : 0;
}
'''


class BdcRead(unittest.TestCase):
    def test_ranges_through_the_tunnel(self):
        d = tempfile.mkdtemp(prefix='wv-bdc-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        code = code.replace('"/dev/shmem/carplaymenu-diag.log"', '"%s/diag.log"' % d)
        code = code.replace('"/dev/shmem/carplaymenu-bdc.log"', '"%s/bdc.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/bdc_read"', '"%s/sw"' % d)
        code = code.replace('open(kWvBdcFile, 0x301', 'open(kWvBdcFile, O_WRONLY | O_CREAT | O_TRUNC')  # the host's flags (0x301 is QNX's)
        stubs = STUBS[:STUBS.index('// beta.24: the HMI')] + RING.replace('FLAG2', '"%s/flag2"' % d)
        rd = ('static const char *rd() { static char b[1 << 20]; b[0] = 0; FILE *x = fopen("%s/bdc.log", "r"); '
              'if (x) { size_t k = fread(b, 1, sizeof b - 1, x); b[k] = 0; fclose(x); } return b; }\n' % d)
        main = MAIN.replace('SW', '"%s/sw"' % d).replace('FLAG', '"%s/flag"' % d)
        open(os.path.join(d, 't.cpp'), 'w').write(stubs + code + rd + main)
        subprocess.run(['c++', '-w', '-pthread', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        p = subprocess.run([os.path.join(d, 't')], capture_output=True, text=True, timeout=200)
        log = open(os.path.join(d, 'bdc.log')).read()
        self.assertEqual(p.returncode, 0, p.stderr[-2000:] + log[-3000:])
        self.assertIn('bdc read: tunnel node 1002', log)
        self.assertIn('range 40 f18f-f191', log)
        self.assertIn('40 f190 (5): 57 4d 57 58 52', log)
        self.assertIn('40 d074 (5): 00 00 ff ff 01', log)
        self.assertNotIn('\n40 d073', log)                  # 7f 22 31: not logged
        self.assertIn('02 silent from 3000: rest of the range skipped', log)
        self.assertIn('2 answered', log)
        self.assertTrue(log.rstrip().endswith('bdc read: done'))


if __name__ == '__main__':
    unittest.main()
