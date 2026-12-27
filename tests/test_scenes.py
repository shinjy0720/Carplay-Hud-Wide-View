import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


class Scenes(unittest.TestCase):
    def test_header_is_what_the_generator_makes(self):
        """device/wvscene.h is generated (device/gen_scenes.py) and kept in git: a drawing changed without the header (or the other way
        round) fails here, not on the car"""
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, 'wvscene.h')
            subprocess.run([sys.executable, os.path.join(ROOT, 'device', 'gen_scenes.py'), out], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            with open(out, encoding='utf-8') as a, open(os.path.join(ROOT, 'device', 'wvscene.h'), encoding='utf-8') as b:
                self.assertEqual(a.read(), b.read(), 'run python3 device/gen_scenes.py and commit device/wvscene.h')

    def test_every_picture_and_both_sizes(self):
        with open(os.path.join(ROOT, 'device', 'wvscene.h'), encoding='utf-8') as f:
            h = f.read()
        for name in ('TUNNEL_IN', 'TUNNEL_SIDE_R', 'TUNNEL_SIDE_L', 'UNDER_IN', 'UNDER_SIDE_R', 'UNDER_SIDE_L', 'OVER_IN', 'OVER_SIDE_R',
                     'OVER_SIDE_L', 'TOLL'):
            self.assertIn('kWvSc_' + name, h)
            self.assertIn('kWvScPx_%s_0[3312]' % name, h)   # 46 x 72
            self.assertIn('kWvScPx_%s_1[1716]' % name, h)   # 33 x 52


if __name__ == '__main__':
    unittest.main()
