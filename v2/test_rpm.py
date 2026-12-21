#!/usr/bin/env python3
"""0.2.0-beta.17: the revs for the Sport rev counter, asked of the DME over the diagnostic gateway (v2/patch20.py HUD_RX, wvRpmThread)
against a fake HSFZ gateway on 127.0.0.1:6801: the gateway's acknowledgement, an alive check and a 'pending' answer on the way, the
answer 41 0c, the drive file's rpm; nothing asked outside Sport; a gauge app holding the lease is left alone. Native, no 2.0 tree.

    python3 v2/test_rpm.py
"""
import os
import socket
import struct
import subprocess
import tempfile
import threading
import time
import unittest

from test_hmi_rx import P

STUBS = r'''
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
#include <dlfcn.h>
#include <pthread.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned u32;
volatile u16 g_self, g_amHost;  // hud.h's (beta.61: the tunnel's candidates)
static unsigned nowMs() { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (unsigned)(t.tv_sec * 1000 + t.tv_nsec / 1000000); }
static void logLine(const char *s) { fprintf(stderr, "%s\n", s); }
static void (*g_log)(const char *) = logLine;
static int wvTestThread(int *, const void *, void *(*f)(void *), void *a) { pthread_t p; return pthread_create(&p, 0, f, a); }
#define pthread_create wvTestThread
// beta.24: the HMI's MOST client (hud.h): Get 05/00 0cd0 answered by the "car" with 8000 / 4 = 2000 rpm when g_testAnswer
static int g_testAnswer, g_testGets;
void wvEngineSpeedSeen(const u8 *, u32);
static bool wvMostGet(u16 dst, u8 fb, u8 inst, u16 fkt) {
  if (dst == 0x5000 && fb == 0x05 && inst == 0 && fkt == 0xCD0)
    g_testGets++;
  if (g_testAnswer && fkt == 0xCD0) { u8 d[2] = { 0x1f, 0x40 }; wvEngineSpeedSeen(d, 2); }
  return true;
}
static bool wvMostSet(u16, u8, u8, u16, const u8 *, u32) { return false; }  // beta.32 (the cluster selection)
static bool wvHudCall(u16, const u8 *, u32) { return false; }  // 1.0.13
static bool wvIsMini6wa() { return false; }
static u16 wvHudHost() { return 0; }
'''

MAIN = r'''
static void show() { char b[128] = {0}; FILE *x = fopen(DRV, "r"); if (x) { fgets(b, sizeof b, x); fclose(x); } printf("%s", b); fflush(stdout); }
int main(int argc, char **argv) {
  g_wvGateway = "127.0.0.1";
  const char *how = argc > 1 ? argv[1] : "";
  if (!strcmp(how, "most") || !strcmp(how, "most-silent"))
    g_wvVehSrc = 0x5000, g_testAnswer = !strcmp(how, "most");
  u8 mid[4] = { 3, 4, 1, 1 }, sport[4] = { 4, 1, 1, 1 };
  wvModeSeen(mid, 4); usleep(700000); show();                  // Mid: nothing asked
  wvModeSeen(sport, 4); usleep(!strcmp(how, "most-silent") ? 4500000 : 1500000); show();  // Sport: the revs
  wvModeSeen(mid, 4); usleep(2000000); wvDriveTick(); show();  // Mid again: stale revs dropped
  fprintf(stderr, "gets %d\n", g_testGets);
  return 0;
}
'''


def frame(ctrl, body):
    return struct.pack('>IH', len(body), ctrl) + body


class Gateway(threading.Thread):
    """HSFZ on 127.0.0.1:6801: answers 01 0c for the DME with 2000 rpm after an alive check and a 'pending'."""

    def __init__(self, obd=True):
        super().__init__(daemon=True)
        self.obd = obd  # False: the DME refuses 01 0c (7f 01 11) and answers only 22 f4 0c
        self.s = socket.socket()
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.s.bind(('127.0.0.1', 6801))
        self.s.listen(4)
        self.requests = []
        self.conns = 0
        self.alive_answered = False

    def stop(self):
        try:
            self.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.s.close()
        self.join(2)

    def run(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            self.conns += 1
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()

    def serve(self, c):
        first = True
        try:
            while True:
                h = c.recv(6, socket.MSG_WAITALL)
                if len(h) < 6:
                    return
                n, ctrl = struct.unpack('>IH', h)
                body = c.recv(n, socket.MSG_WAITALL) if n else b''
                if ctrl == 0x13:
                    self.alive_answered = True
                    continue
                self.requests.append(body)
                c.sendall(frame(2, body))                                  # the gateway's acknowledgement
                if first:
                    c.sendall(frame(0x12, b''))                            # an alive check
                    c.sendall(frame(1, bytes([0x12, 0xf4, 0x7f, 0x01, 0x78])))   # pending
                    first = False
                if body[2:4] == bytes([0x22, 0xf4]):
                    c.sendall(frame(1, bytes([0x12, 0xf4, 0x62, 0xf4, 0x0c, 0x0b, 0xb8])))   # 3000 / 4 = 750 rpm
                elif not self.obd:
                    c.sendall(frame(1, bytes([0x12, 0xf4, 0x7f, 0x01, 0x11])))
                else:
                    c.sendall(frame(1, bytes([0x12, 0xf4, 0x41, 0x0c, 0x1f, 0x40])))   # 8000 / 4 = 2000 rpm
        except OSError:
            return


class Rpm(unittest.TestCase):
    def build(self):
        d = tempfile.mkdtemp(prefix='wv-rpm-')
        code = P.HUD_RX
        code = code[:code.index('// MOST capture (switch most_capture')]
        for f in ('climate', 'drive', 'pos', 'gps'):
            code = code.replace('"/dev/shmem/carplaymenu-%s"' % f, '"%s/%s"' % (d, f))
        open(os.path.join(d, 't.cpp'), 'w').write(STUBS + code + MAIN.replace('DRV', '"%s/drive"' % d))
        subprocess.run(['c++', '-w', '-pthread', '-o', os.path.join(d, 't'), os.path.join(d, 't.cpp'), '-ldl'], check=True)
        return os.path.join(d, 't')

    def test_revs_on_most_first(self):  # beta.24: 05/00 0cd0 answers: the gateway is not used
        gw = Gateway()
        gw.start()
        try:
            r = subprocess.run([self.build(), 'most'], check=True, capture_output=True, text=True, timeout=30)
        finally:
            gw.stop()
        out = r.stdout.splitlines()
        self.assertRegex(out[0], r'^drv1 \d+ 0 0 0 0$')
        self.assertRegex(out[1], r'^drv1 \d+ 1 2000 0 0$')
        self.assertRegex(out[2], r'^drv1 \d+ 0 0 0 0$')
        self.assertEqual(gw.conns, 0)
        self.assertIn('the revs on MOST (05/00 0cd0 from 5000): 2000 rpm', r.stderr)
        gets = int(r.stderr.split('gets ')[-1])
        self.assertTrue(5 <= gets <= 12, gets)                             # every 150 ms in Sport (1.5 s), none in Mid

    def test_gateway_when_most_is_silent(self):  # beta.24: no answer to the Get for 3 s: the gateway as before
        gw = Gateway()
        gw.start()
        try:
            r = subprocess.run([self.build(), 'most-silent'], check=True, capture_output=True, text=True, timeout=30)
        finally:
            gw.stop()
        self.assertRegex(r.stdout.splitlines()[1], r'^drv1 \d+ 1 2000 0 0$')
        self.assertIn('no answer on MOST (05/00 0cd0 to 5000)', r.stderr)
        self.assertTrue(gw.requests)

    def test_revs_from_the_dme_in_sport_only(self):
        gw = Gateway()
        gw.start()
        try:
            r = subprocess.run([self.build()], check=True, capture_output=True, text=True, timeout=30)
        finally:
            gw.stop()
        out = r.stdout.splitlines()
        self.assertRegex(out[0], r'^drv1 \d+ 0 0 0 0$')
        self.assertRegex(out[1], r'^drv1 \d+ 1 2000 0 0$')
        self.assertRegex(out[2], r'^drv1 \d+ 0 0 0 0$')
        self.assertTrue(gw.requests)
        self.assertTrue(all(b == bytes([0xf4, 0x12, 0x01, 0x0c]) for b in gw.requests), gw.requests)
        self.assertTrue(gw.alive_answered)
        self.assertGreater(len(gw.requests), 3)                            # a few a second while in Sport
        self.assertIn('the revs from the DME: 2000 rpm', r.stderr)

    def test_uds_when_the_dme_refuses_obd(self):  # beta.18: 22 f4 0c after three refusals of 01 0c
        gw = Gateway(obd=False)
        gw.start()
        try:
            r = subprocess.run([self.build()], check=True, capture_output=True, text=True, timeout=30)
        finally:
            gw.stop()
        self.assertRegex(r.stdout.splitlines()[1], r'^drv1 \d+ 1 750 0 0$')
        self.assertIn(bytes([0xf4, 0x12, 0x22, 0xf4, 0x0c]), gw.requests)
        self.assertIn('the revs from the DME: 750 rpm (22 f40c)', r.stderr)

    def test_a_gauge_app_holding_the_gateway_is_left_alone(self):
        lease = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        lease.bind(('127.0.0.1', 42861))
        lease.settimeout(5)
        gw = Gateway()
        gw.start()
        try:
            r = subprocess.run([self.build()], check=True, capture_output=True, text=True, timeout=30)
            asked = lease.recv(1)                                          # "I am waiting", as the gauges' reserve_gateway
        finally:
            gw.stop()
            lease.close()
        self.assertEqual(asked, b'\x01')
        self.assertEqual(gw.conns, 0)
        self.assertRegex(r.stdout.splitlines()[1], r'^drv1 \d+ 1 0 0 0$')


if __name__ == '__main__':
    unittest.main()
