"""1.1.38: the kind word under the screen camera (v2/sckind.h): no blinking between kinds read by turns, and a second kind does show."""
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(os.path.dirname(HERE), 'v2')
PROG = r'''
#include <stdio.h>
#include "sckind.h"
int main(int argc, char **argv) {  /* argv: the first shown kind, then each read's kind; prints the kind shown after each read */
  int shown = 0, pend = -1;
  sscanf(argv[1], "%d", &shown);
  for (int i = 2; i < argc; i++) {
    int k = 0;
    sscanf(argv[i], "%d", &k);
    shown = scKindPick(shown, &pend, k);
    printf("%d ", shown);
  }
  return 0;
}
'''


class KindWord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
        if not cc:
            raise unittest.SkipTest('no C compiler')
        cls.tmp = tempfile.TemporaryDirectory()
        src = os.path.join(cls.tmp.name, 'k.c')
        open(src, 'w').write(PROG)
        cls.exe = os.path.join(cls.tmp.name, 'k')
        subprocess.run([cc, '-O1', '-I', V2, '-o', cls.exe, src], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_(self, first, *reads):
        out = subprocess.run([self.exe, str(first)] + [str(r) for r in reads], capture_output=True, text=True, check=True).stdout
        return [int(x) for x in out.split()]

    def test_unknown_never_replaces(self):
        self.assertEqual(self.run_(2, 0, 0, 0), [2, 2, 2])

    def test_by_turns_does_not_blink(self):  # 1.1.34's TMAP: 5 0 5 2 5 ... with 5 shown
        self.assertEqual(self.run_(5, 0, 5, 2, 5, 2, 5), [5, 5, 5, 5, 5, 5])

    def test_another_kind_twice_shows(self):  # 1.1.34 never showed it
        self.assertEqual(self.run_(2, 5, 5, 5), [2, 5, 5])

    def test_unknown_between_still_twice(self):
        self.assertEqual(self.run_(2, 5, 0, 5), [2, 2, 5])

    def test_from_unknown(self):
        self.assertEqual(self.run_(0, 4, 4), [0, 4])


if __name__ == '__main__':
    unittest.main()
