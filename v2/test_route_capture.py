#!/usr/bin/env python3
"""1.0.19: switch route_capture writes every route guidance message whole into rghook.log (the user 12/23: do TMAP / KakaoNavi /
Naver Map send speed-camera warnings inside CarPlay's route guidance? a drive past a camera with this on shows it).

The patched rghook.c's read() hook on this computer (as v2/test_reask.py): a 0x5202 with a long text, a 0x5201 with a binary field;
the log must hold one "RGCAP <ms> <id>" line each, the text whole and the binary as hex. Without the switch (1.1.16): only the first 60 messages of a run.

    UPSTREAM=<patched 2.0 tree> python3 v2/test_route_capture.py
"""
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

UP = Path(os.environ.get('UPSTREAM', '/tmp/b20')).resolve()
HARNESS = r'''
#define read rg_read_hook
#define write rg_write_hook
#include "rghook.c"
#undef read
#undef write
#include <time.h>
#include <stdarg.h>
extern int open(const char *, int, ...); extern int close(int); extern long write(int, const void *, unsigned long);
extern long read(int, void *, unsigned long); extern int unlink(const char *); extern int rename(const char *, const char *);
extern long strtol(const char *, char **, int); extern char *getenv(const char *); extern int strncmp(const char *, const char *, unsigned long);
static long h_write(int fd, const void *b, size_t n) { return write(fd, b, n); }
static long h_read(int fd, void *b, size_t n) { return read(fd, b, n); }
static int h_open(const char *p, int f, ...) {  /* only the switch folder is real */
  const char *c = getenv("RGHOOK_CFG");
  return c && !strncmp(p, c, strlen(c)) ? open(p, 0) : -1;
}
int spawnle(int m, const char *p, const char *a, ...) { return -1; }
static int h_clock(int c, struct rg_ts *t) { (void)c; return clock_gettime(CLOCK_MONOTONIC, (struct timespec *)t); }
int main(int argc, char **argv) {   /* argv: transport fd, control session id, log file */
  r_open = h_open; r_write = (long (*)(int, const void *, size_t))h_write; r_read = (long (*)(int, void *, size_t))h_read;
  r_close = close; r_unlink = unlink; r_rename = rename; inited = 1;
  logfd = open(argv[3], 0101 | 01000, 0644);  /* O_WRONLY | O_CREAT | O_TRUNC (Linux) */
  r_clock = h_clock;
  transport_fd = (int)strtol(argv[1], 0, 10);
  ctl_sess = (int)strtol(argv[2], 0, 10);
  static unsigned char b[70000];
  while (rg_read_hook(transport_fd, b, sizeof b) > 0)
    ;
  return 0;
}
'''
SESS = 1


def cks(b):
    return (0x100 - (sum(b) & 0xff)) & 0xff


def packet(seq, ack, payload):
    h = bytes([0xff, 0x5a]) + struct.pack('>H', 9 + len(payload) + 1) + bytes([0x40, seq & 0xff, ack & 0xff, SESS])
    h += bytes([cks(h)])
    return h + payload + bytes([cks(payload)])


def control(mid, params=b''):
    return b'\x40\x40' + struct.pack('>HH', 6 + len(params), mid) + params


def tlv(pid, v):
    return struct.pack('>HH', len(v) + 4, pid) + v


LONG = '과속단속 카메라 60km/h 300m 앞 ' * 6  # longer than the debug line's 520 bytes would keep


class RouteCapture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang'):
            raise unittest.SkipTest('clang not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='wv-rgcap-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run(['clang', '-w', '-I', str(UP / 'src'), '-o', str(cls.exe), str(d / 'h.c')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_session(self, switch):
        d = Path(tempfile.mkdtemp(dir=self.tmp.name))
        cfg = d / 'cfg'
        cfg.mkdir()
        if switch:
            (cfg / 'route_capture').write_text('1')
        log = d / 'rghook.log'
        a, b = socket.socketpair()
        env = dict(os.environ, RGHOOK_CFG=str(cfg))
        p = subprocess.Popen([str(self.exe), str(a.fileno()), str(SESS), str(log)], pass_fds=[a.fileno()], env=env)
        a.close()
        msgs = [control(0x1D02), control(0xAA05),
                control(0x5201, tlv(1, b'\x01') + tlv(13, struct.pack('>HH', 0, 1)) + tlv(4, struct.pack('>I', 300))),
                control(0x5202, tlv(1, struct.pack('>H', 1)) + tlv(2, LONG.encode() + b'\0') + tlv(3, b'\x0b'))]
        for k, m in enumerate(msgs):
            b.sendall(packet(10 + k, 5, m))
            time.sleep(0.05)
        time.sleep(0.2)
        b.shutdown(socket.SHUT_WR)
        b.settimeout(2)
        try:
            while b.recv(65536):
                pass
        except socket.timeout:
            pass
        b.close()
        p.wait(timeout=5)
        return log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''

    def test_every_message_whole(self):
        t = self.run_session(True)
        caps = [l for l in t.splitlines() if l.startswith('RGCAP ')]
        self.assertEqual(len(caps), 2, t[-2000:])
        self.assertRegex(caps[0], r'^RGCAP \d+ 5201 1=01 13=00000001 4=0000012c$')
        self.assertIn('RGCAP', caps[1])
        self.assertIn(' 5202 1=0001 2="' + LONG + '" 3=0b', caps[1])

    def test_first_messages_without_the_switch(self):
        # 1.1.16: without the switch only the first 60 messages of a run (here both)
        caps = [l for l in self.run_session(False).splitlines() if l.startswith('RGCAP ')]
        self.assertEqual(len(caps), 2)
        self.assertNotIn(LONG[:10], caps[1])  # texts as their length only
        self.assertRegex(caps[1], r' 2=<text \d+> ')


if __name__ == '__main__':
    unittest.main()
