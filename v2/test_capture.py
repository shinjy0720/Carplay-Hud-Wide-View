#!/usr/bin/env python3
"""0.2.0-beta.22: the MOST capture (v2/hud_rx.inc wvCapture) keeps a busy message (the vehicle FBlock's 100 ms counters, which filled
1 MB in 5 minutes on the car of 12/16) to one line every 10 s after its first 40 changes, while a button's few changes (the climate)
still go in at once. Native, no 2.0 tree.

    python3 v2/test_capture.py
"""
import os
import subprocess
import tempfile
import unittest

from test_hmi_rx import P, STUBS

MAIN = r'''
int main() {
  u8 d[4] = {0};
  for (u32 i = 0; i < 3000; i++) {                      // 5 minutes of a 100 ms counter (05/00 ca2)
    g_now += 100; d[0] = (u8)i; d[1] = (u8)(i >> 8);
    wvCapture(0x05, 0, 0xca2, 0xc, d, 2);
    if (i == 1500) { u8 c[3] = {1, 2, 3}; wvCapture(0x71, 0, 0x222, 0xc, c, 3); c[2] = 4; wvCapture(0x71, 0, 0x222, 0xc, c, 3);
                     c[2] = 3; wvCapture(0x71, 0, 0x222, 0xc, c, 3); }   // a button: on, off, on in 0 ms: all three kept
  }
  return 0;
}
'''


class Capture(unittest.TestCase):
    def test_busy_message_thinned_button_kept(self):
        d = tempfile.mkdtemp(prefix='wv-cap-')
        code = P.HUD_RX
        code = code[:code.index('void onData(')]
        code = code.replace('"/dev/shmem/carplaymenu-most.log"', '"%s/most.log"' % d)
        code = code.replace('"/var/opt/hmi/data/rw/carplaymenu/most_capture"', '"%s/sw"' % d)
        code = code.replace('"/dev/shmem/carplaymenu-climate"', '"%s/clim"' % d).replace('"/dev/shmem/carplaymenu-drive"', '"%s/drv"' % d)
        code = code.replace('"/dev/shmem/carplaymenu-pos"', '"%s/pos"' % d).replace('"/dev/shmem/carplaymenu-gps"', '"%s/gps"' % d)
        open(os.path.join(d, 'sw'), 'w').write('1\n')
        open(os.path.join(d, "t.cpp"), "w").write(STUBS + "static const unsigned kFBlock = 0x82;\n" + code + MAIN)
        subprocess.run(['c++', '-w', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp')], check=True)
        subprocess.run([os.path.join(d, 't')], check=True, capture_output=True)
        lines = open(os.path.join(d, 'most.log')).read().splitlines()
        busy = [l for l in lines if ' 05.00 ca2 ' in l]
        clim = [l for l in lines if ' 71.00 222 ' in l]
        self.assertEqual(len(clim), 3, clim)
        self.assertLessEqual(len(busy), 40 + 300 // 10 + 1)              # 40, then one every 10 s (was 3000)
        self.assertGreaterEqual(len(busy), 40 + 300 // 10 - 6)


if __name__ == '__main__':
    unittest.main(verbosity=2)
