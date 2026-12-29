#!/usr/bin/env python3
"""1.0.15 / 1.0.27: StartRouteGuidanceUpdates asked once more when no route message came after it (the user 12/22: KakaoNavi guidance started
on the phone before the ignition never reached the HUD; started after the CarPlay connection it did).

The patched rghook.c's read() hook on this computer, as the upstream link test builds it: the phone's control packets go in through
one end of a socket pair, and what the hook writes towards the phone (its injected requests) comes out of the other end.

    UPSTREAM=<patched 2.0 tree> python3 v2/test_reask.py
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
extern int open(const char *, int, ...); extern int close(int); extern long write(int, const void *, unsigned long);
extern long read(int, void *, unsigned long); extern int unlink(const char *); extern int rename(const char *, const char *);
extern long strtol(const char *, char **, int);
static long h_write(int fd, const void *b, size_t n) { return write(fd, b, n); }
static long h_read(int fd, void *b, size_t n) { return read(fd, b, n); }
static int h_open(const char *p, int f, ...) { return -1; }
int spawnle(int m, const char *p, const char *a, ...) { return -1; }
static int h_clock(int c, struct rg_ts *t) { (void)c; return clock_gettime(CLOCK_MONOTONIC, (struct timespec *)t); } /* QNX 2 = Linux 1 */
int main(int argc, char **argv) {   /* argv: transport fd, control session id */
  r_open = h_open; r_write = (long (*)(int, const void *, size_t))h_write; r_read = (long (*)(int, void *, size_t))h_read;
  r_close = close; r_unlink = unlink; r_rename = rename; inited = 1; logfd = -1;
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


class ReAsk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang'):
            raise unittest.SkipTest('clang not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='wv-reask-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run(['clang', '-w', '-DWV_REASK_MS=300u', '-DWV_ENDASK_MS=300u', '-DWV_ENDASK2_MS=600u', '-DWV_ZEROASK_MS=300u', '-DWV_ZEROASK2_MS=600u', '-DWV_STOPSTART=1', '-I', str(UP / 'src'), '-o', str(cls.exe), str(d / 'h.c')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def session(self, steps):
        """steps: packets to send, or a number = seconds to wait; the StartRouteGuidanceUpdates requests the hook wrote"""
        a, b = socket.socketpair()
        p = subprocess.Popen([str(self.exe), str(a.fileno()), str(SESS)], pass_fds=[a.fileno()])
        a.close()
        seq = 10
        for s in steps:
            if isinstance(s, (int, float)):
                time.sleep(s)
            else:
                b.sendall(packet(seq, 5, s))
                seq += 1
                time.sleep(0.05)
        time.sleep(0.2)
        b.shutdown(socket.SHUT_WR)
        got = b''
        b.settimeout(2)
        try:
            while True:
                c = b.recv(65536)
                if not c:
                    break
                got += c
        except socket.timeout:
            pass
        b.close()
        p.wait(timeout=5)
        self.stops = sum(1 for i in range(len(got) - 5) if got[i:i + 2] == b'\x40\x40' and got[i + 4:i + 6] == b'\x52\x03')
        return sum(1 for i in range(len(got) - 5) if got[i:i + 2] == b'\x40\x40' and got[i + 4:i + 6] == b'\x52\x00')

    def accepted(self):
        return [control(0x1D02), control(0xAA05)]

    def test_no_route_message_asks_once_more(self):
        n = self.session(self.accepted() + [0.5, control(0xAE01), 0.5, control(0xAE01), control(0xAE01)])
        self.assertEqual(n, 2)

    def test_route_message_no_second_request(self):
        rgu = control(0x5201, tlv(1, b'\x01') + tlv(13, struct.pack('>H', 0)))
        man = control(0x5202, tlv(1, struct.pack('>H', 0)) + tlv(2, b'Road\x00'))
        n = self.session(self.accepted() + [rgu, man, 0.5, control(0xAE01), 0.5, control(0xAE01)])
        self.assertEqual(n, 1)
        self.assertEqual(self.stops, 0)

    def test_active_without_its_maneuver_restarts_once(self):
        # 1.0.27: KakaoNavi / Naver Map started before the ignition: the state says maneuver 3 is current, maneuver 3 never comes
        rgu = control(0x5201, tlv(1, b'\x01') + tlv(13, struct.pack('>H', 3)))
        n = self.session(self.accepted() + [rgu, 0.5, rgu, control(0xAE01), 0.5, rgu, control(0xAE01), control(0xAE01)])
        self.assertEqual(self.stops, 1)
        self.assertEqual(n, 2)

    def test_active_with_its_maneuver_later_no_restart(self):
        rgu = control(0x5201, tlv(1, b'\x01') + tlv(13, struct.pack('>H', 3)))
        man = control(0x5202, tlv(1, struct.pack('>H', 3)) + tlv(2, b'Road\x00'))
        n = self.session(self.accepted() + [rgu, 0.1, man, 0.5, rgu, control(0xAE01), 0.5, control(0xAE01)])
        self.assertEqual(self.stops, 0)
        self.assertEqual(n, 1)

    def test_not_before_the_time(self):
        n = self.session(self.accepted() + [control(0xAE01), control(0xAE01)])
        self.assertEqual(n, 1)

    def test_early_end_restarts(self):
        # 1.1.37: KakaoNavi started before CarPlay: active 4 s, then no route for good
        act = control(0x5201, tlv(1, b'\x01'))
        end = control(0x5201, tlv(1, b'\x00'))
        n = self.session(self.accepted() + [act, 0.1, end, 0.5, control(0xAE01), 0.8, control(0xAE01), 0.5, control(0xAE01)])
        self.assertEqual(self.stops, 2)
        self.assertEqual(n, 3)

    def test_never_active_restarts(self):
        # 1.1.40: a firmware/app that sends one route message with route_state 0 and no maneuvers (KakaoNavi / Naver Map started
        # before CarPlay): the route never goes active, so the updates are stopped and started to make the app resend from the start
        rgu = control(0x5201, tlv(1, b'\x00'))
        n = self.session(self.accepted() + [rgu, 0.4, control(0xAE01)])
        self.assertEqual(self.stops, 1)
        self.assertEqual(n, 2)

    def test_never_active_restarts_twice_then_stops(self):
        # at most twice a link, as the other re-asks
        rgu = control(0x5201, tlv(1, b'\x00'))
        n = self.session(self.accepted() + [rgu, 0.4, control(0xAE01), 0.4, control(0xAE01), 0.4, control(0xAE01)])
        self.assertEqual(self.stops, 2)
        self.assertEqual(n, 3)

    def test_active_message_no_zero_restart(self):
        # a route that does go active must NOT trigger the never-active restart
        rgu = control(0x5201, tlv(1, b'\x01'))
        n = self.session(self.accepted() + [rgu, 0.4, control(0xAE01), 0.4, control(0xAE01)])
        self.assertEqual(self.stops, 0)
        self.assertEqual(n, 1)

    def test_early_end_then_route_again_no_restart(self):
        act = control(0x5201, tlv(1, b'\x01'))
        end = control(0x5201, tlv(1, b'\x00'))
        n = self.session(self.accepted() + [act, 0.1, end, 0.1, act, 0.5, control(0xAE01), 0.5, control(0xAE01)])
        self.assertEqual(self.stops, 0)
        self.assertEqual(n, 1)


if __name__ == '__main__':
    unittest.main()
