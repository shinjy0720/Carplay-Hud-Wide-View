#!/usr/bin/env python3
"""Wide View 0.2's bootloop guard step in the patched boot.sh (v2/patch20.py BOOT): 2 failed boots in a row -> wideview_off +
wv_guard_off, the 3rd -> 2.0's safe mode as before; a Wide View already switched off by the user is left alone.

    UPSTREAM=<patched 2.0 tree> python3 v2/test_guard.py"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

UP = Path(os.environ.get('UPSTREAM', '/tmp/b20')).resolve()
BOOT = UP / 'plugin' / 'boot.sh'


@unittest.skipUnless(shutil.which('ksh'), 'no ksh')
class BootGuardWideView(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.d = self.tmp / 'carplaymenu'
        self.pl = self.tmp / 'Plugins/CarPlayMenu'
        self.d.mkdir()
        self.pl.mkdir(parents=True)
        (self.pl / 'CarPlayMenu.manifest').write_text('m')
        b = self.tmp / 'bin'
        b.mkdir()
        (b / 'pidin').write_text('#!/bin/sh\nexit 0\n')
        (b / 'pidin').chmod(0o755)
        self.env = dict(os.environ, CPM_DIR=str(self.d), CPM_PLUGIN_DIR=str(self.pl), CPM_LOG=str(self.tmp / 'log'),
                        CPM_ROUTE_PPS=str(self.tmp / 'rg'), PATH='%s:%s' % (b, os.environ['PATH']))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def boot(self, good=False):
        subprocess.run(['ksh', str(BOOT)], env=self.env, check=True, capture_output=True)
        if good:
            (self.d / 'boot_pending').unlink(missing_ok=True)

    def test_one_failed_boot_keeps_wide_view(self):
        self.boot(), self.boot()
        self.assertFalse((self.d / 'wideview_off').exists())

    def test_two_failed_boots_turn_wide_view_off(self):
        self.boot(), self.boot(), self.boot()
        self.assertTrue((self.d / 'wideview_off').exists())
        self.assertEqual((self.d / 'wv_guard_off').read_text().strip(), '2')
        self.assertFalse((self.d / 'safe_mode').exists())
        self.assertIn('WIDE VIEW OFF', (self.d / 'boot_guard.log').read_text())

    def test_third_failed_boot_still_safe_mode(self):
        for _ in range(4):
            self.boot()
        self.assertTrue((self.d / 'safe_mode').exists())
        self.assertTrue((self.d / 'wideview_off').exists())

    def test_user_switched_off_left_alone(self):
        (self.d / 'wideview_off').write_text('1')
        self.boot(), self.boot(), self.boot()
        self.assertFalse((self.d / 'wv_guard_off').exists())

    def test_good_boot_between_resets(self):
        self.boot(), self.boot(good=True), self.boot(), self.boot(good=True), self.boot()
        self.assertFalse((self.d / 'wideview_off').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
