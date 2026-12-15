#!/usr/bin/env python3
"""0.2.0-beta.16: the menu's "Restart to apply" (plugin/restart.sh from v2/patch20.py RESTART) is the system's app reset
(OnOffDSICommander appreset, as the installer app does), never a hard reboot. Run with mksh (the head unit's ksh).

    python3 v2/test_restart.py
"""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SH = shutil.which('mksh') or shutil.which('ksh')


def script(d):
    s = open(os.path.join(HERE, 'patch20.py'), encoding='utf-8').read()
    body = s.split('RESTART = r"""', 1)[1].split('"""', 1)[0]
    body = (body.replace('/opt/car/bin/OnOffDSICommander', d + '/car/OnOffDSICommander')
            .replace('/opt/core/bin/OnOffDSICommander', d + '/core/OnOffDSICommander')
            .replace('LOG=/dev/shmem/carplaymenu.log', 'LOG=' + d + '/log').replace('sleep 1', 'true')
            .replace('"on -f hu-jacinto', '"' + d + '/on -f hu-jacinto').replace('"on -f hu-omap', '"' + d + '/on -f hu-omap')
            .replace('    on) ;;', '    ' + d + '/on) ;;'))
    f = os.path.join(d, 'restart.sh')
    open(f, 'w').write(body)
    return f


def exe(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write('#!/bin/sh\n' + text)
    os.chmod(path, 0o755)


@unittest.skipUnless(SH, 'no ksh / mksh')
class Restart(unittest.TestCase):
    def run_in(self, on_ok, core):
        d = tempfile.mkdtemp(prefix='wv-restart-')
        exe(d + '/on', ('echo "$@" > %s/called\nexit 0\n' % d) if on_ok else 'exit 1\n')
        if core:
            exe(d + '/core/OnOffDSICommander', 'echo "$@" > %s/called\n' % d)
        r = subprocess.run([SH, script(d)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        called = open(d + '/called').read().strip() if os.path.exists(d + '/called') else ''
        return open(d + '/log').read(), called

    def test_other_node_first(self):
        log, called = self.run_in(True, True)
        self.assertEqual(called, '-f hu-jacinto %s appreset' % called.split()[2])
        self.assertIn('app reset sent', log)

    def test_local_commander(self):
        log, called = self.run_in(False, True)
        self.assertEqual(called, 'appreset')
        self.assertIn('app reset sent', log)

    def test_none_no_reboot(self):
        log, called = self.run_in(False, False)
        self.assertEqual(called, '')
        self.assertIn('not restarted', log)
        s = open(os.path.join(HERE, 'patch20.py'), encoding='utf-8').read().split('RESTART = r"""', 1)[1].split('"""', 1)[0]
        self.assertNotIn('libcpreboot', s.split('\nLOG=')[1])   # no hard reboot anywhere in the script


if __name__ == '__main__':
    unittest.main(verbosity=2)
