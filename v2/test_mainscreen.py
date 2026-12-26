"""1.0.22 test build: v2/mainscreen.h's parser (the CarPlay screen's keyframes, switch screen_probe) against a made-up stream 110.

A test clip from ffmpeg (a keyframe every 5 pictures), wrapped as the iPhone sends a screen stream (an avcC configuration message, then
each picture as length-prefixed NAL units, ChaCha20-Poly1305 with the 128-byte header as AAD and the picture counter as nonce), is fed
to ms_feed in pieces of odd sizes (as recv returns them). Expected: every keyframe kept, whole and checked, in mainscreen.h264, the
other pictures only looked at (one ChaCha20 block each), and the file decodes to as many pictures as there were keyframes.

  UPSTREAM=<patched nbtevo-carplay-advanced> python3 v2/test_mainscreen.py   (for src/chachapoly.h; default ../st1ng/...)"""
import os, re, shutil, struct, subprocess, sys, tempfile, unittest
from pathlib import Path

try:
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
except ImportError:
    ChaCha20Poly1305 = None

HERE = Path(__file__).resolve().parent
UP = Path(os.environ.get('UPSTREAM', HERE.parent.parent / 'st1ng' / 'nbtevo-carplay-advanced'))

HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8;
#include "chachapoly.h"
#define MS_HOST_CORE
#define open(p, f, m) open(MS_OUT, O_WRONLY | O_CREAT | O_TRUNC, m)
#include "mainscreen.h"
#undef open
static void ms_log(const char *s) { printf("log %s\n", s); }
static void ms_feed_begin(void) {}
static void ms_feed_add(const u8 *d, u32 n) { (void)d; (void)n; }
static void ms_feed_end(void) {}
static int ms_rec_full(void) { return 1; }
static u32 g_t = 1000;
static u32 ms_now(void) { return g_t += 2000; }
static int ms_gps_line(char *b, int n) { snprintf(b, n, "gps1 %u 3757050 12697800 90 42 4 1", g_t / 1000); return 1; }
int main(int argc, char **argv) {
  FILE *k = fopen(argv[2], "rb"), *r = fopen(argv[1], "rb");
  if (!k || !r || fread(g_ms_key, 1, 32, k) != 32) return 2;
  g_ms_key_ok = 1;
  ms_track_push("g 1500 gps1 1 3757000 12697800 88 40 4 1");
  ms_track_push("g 2500 gps1 2 3757010 12697800 89 41 4 1");
  static u8 buf[1 << 22];
  size_t n = fread(buf, 1, sizeof buf, r), at = 0, step = 1;
  while (at < n) {   /* pieces of 1, 2, 3 ... 4097 bytes, as recv may return them */
    size_t c = step < n - at ? step : n - at;
    ms_feed(&g_ms, buf + at, (u32)c);
    at += c;
    step = step * 7 % 4099 + 1;
  }
  if (g_ms.fd >= 0) close(g_ms.fd);
  printf("frames %u keys %u kept %u bad %u configs %u whole %u counter %llu\n", g_ms.frames, g_ms.keys, g_ms.kept, g_ms.bad,
         g_ms.configs, g_ms.wholepass, g_ms.counter);
  return 0;
}
'''


def header(size, op):
    return struct.pack('<IB', size, op) + bytes(123)


def nals(annexb):
    return [p for p in re.split(b'\x00\x00\x00?\x01', annexb) if p]


@unittest.skipIf(ChaCha20Poly1305 is None or not shutil.which('ffmpeg') or not shutil.which('cc'), 'needs cryptography, ffmpeg, cc')
class MainScreen(unittest.TestCase):
    def test_keyframes_kept_the_rest_looked_at(self):
        d = tempfile.mkdtemp()
        try:
            src = os.path.join(d, 'src.h264')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=640x480:rate=10', '-frames:v', '20',
                            '-c:v', 'libx264', '-g', '5', '-keyint_min', '5', '-sc_threshold', '0', '-bf', '0',
                            '-x264-params', 'aud=1', '-f', 'h264', src], check=True)
            units = nals(open(src, 'rb').read())
            sps = next(u for u in units if u[0] & 0x1f == 7)
            pps = next(u for u in units if u[0] & 0x1f == 8)
            pics, cur = [], []
            for u in units:   # access units: an AUD starts one; SPS / PPS / SEI go with the next picture's slices
                t = u[0] & 0x1f
                if t == 9 and cur:
                    pics.append(cur)
                    cur = []
                if t in (7, 8):
                    continue
                cur.append(u)
            if cur:
                pics.append(cur)
            avcc = bytes([1, sps[1], sps[2], sps[3], 0xff, 0xe1]) + struct.pack('>H', len(sps)) + sps + b'\x01' + \
                struct.pack('>H', len(pps)) + pps
            key = os.urandom(32)
            aead = ChaCha20Poly1305(key)
            raw = header(8 + len(avcc), 1) + b'\x00' * 4 + b'avcC' + avcc   # the configuration, in the clear
            keys = 0
            for i, pic in enumerate(pics):
                body = b''.join(struct.pack('>I', len(u)) + u for u in pic)
                keys += any(u[0] & 0x1f == 5 for u in pic)
                h = header(len(body) + 16, 0)
                raw += h + aead.encrypt(b'\x00' * 4 + struct.pack('<Q', i), body, h)
            open(os.path.join(d, 'raw'), 'wb').write(raw)
            open(os.path.join(d, 'key'), 'wb').write(key)
            hc = os.path.join(d, 'h.c')
            open(hc, 'w').write(HARNESS)
            out = os.path.join(d, 'mainscreen.h264')
            exe = os.path.join(d, 'h')
            subprocess.run(['cc', '-O1', '-w', '-I', str(HERE), '-I', str(UP / 'src'), '-DMS_OUT="%s"' % out, hc, '-o', exe], check=True)
            r = subprocess.run([exe, os.path.join(d, 'raw'), os.path.join(d, 'key')], capture_output=True, text=True, check=True)
            print(r.stdout)
            m = dict(re.findall(r'(\w+) (\d+)', r.stdout.splitlines()[-1]))
            self.assertEqual(int(m['frames']), len(pics))
            self.assertEqual(int(m['counter']), len(pics))
            self.assertEqual(int(m['bad']), 0)
            self.assertEqual(int(m['configs']), 1)
            self.assertEqual(int(m['keys']), keys)
            self.assertEqual(int(m['kept']), keys)
            self.assertGreaterEqual(keys, 4)
            # with an AUD first in every picture the first block cannot tell: each picture is decrypted whole then
            self.assertEqual(int(m['whole']), len(pics))
            # the file: as many pictures as keyframes, each on its own
            dec = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                                  'stream=nb_read_frames', '-of', 'csv=p=0', out], capture_output=True, text=True)
            self.assertEqual(dec.returncode, 0, dec.stderr)
            self.assertEqual(int(dec.stdout.strip()), keys)
            # 1.0.26: a "k" tag per kept keyframe, the queued track once, read back by tools/adas/capture_tags.py
            sys.path.insert(0, str(HERE.parent / 'tools' / 'adas'))
            import capture_tags
            tags = capture_tags.read_tags(open(out, 'rb').read())
            ks = [t for t in tags if t['kind'] == 'k']
            gs = [t for t in tags if t['kind'] == 'g']
            self.assertEqual([t['frame'] for t in ks], list(range(1, keys + 1)))
            self.assertEqual(len(gs), 2)
            self.assertEqual(ks[0]['gps']['heading'], 90)
            self.assertAlmostEqual(ks[0]['gps']['lat'], 37.5705)
            self.assertEqual(gs[1]['gps']['kmh'], 41)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_first_block_tells_without_a_delimiter(self):
        """no AUD: the slice is the first NAL unit, so only keyframes are decrypted whole"""
        d = tempfile.mkdtemp()
        try:
            src = os.path.join(d, 'src.h264')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=10', '-frames:v', '15',
                            '-c:v', 'libx264', '-g', '5', '-keyint_min', '5', '-sc_threshold', '0', '-bf', '0',
                            '-f', 'h264', src], check=True)
            units = nals(open(src, 'rb').read())
            sps = next(u for u in units if u[0] & 0x1f == 7)
            pps = next(u for u in units if u[0] & 0x1f == 8)
            pics = [[u] for u in units if u[0] & 0x1f in (1, 5)]
            avcc = bytes([1, sps[1], sps[2], sps[3], 0xff, 0xe1]) + struct.pack('>H', len(sps)) + sps + b'\x01' + \
                struct.pack('>H', len(pps)) + pps
            key = os.urandom(32)
            aead = ChaCha20Poly1305(key)
            raw = header(8 + len(avcc), 1) + b'\x00' * 4 + b'avcC' + avcc
            keys = sum(1 for p in pics if p[0][0] & 0x1f == 5)
            for i, pic in enumerate(pics):
                body = b''.join(struct.pack('>I', len(u)) + u for u in pic)
                h = header(len(body) + 16, 0)
                raw += h + aead.encrypt(b'\x00' * 4 + struct.pack('<Q', i), body, h)
            open(os.path.join(d, 'raw'), 'wb').write(raw)
            open(os.path.join(d, 'key'), 'wb').write(key)
            hc = os.path.join(d, 'h.c')
            open(hc, 'w').write(HARNESS)
            out = os.path.join(d, 'mainscreen.h264')
            exe = os.path.join(d, 'h')
            subprocess.run(['cc', '-O1', '-w', '-I', str(HERE), '-I', str(UP / 'src'), '-DMS_OUT="%s"' % out, hc, '-o', exe], check=True)
            r = subprocess.run([exe, os.path.join(d, 'raw'), os.path.join(d, 'key')], capture_output=True, text=True, check=True)
            m = dict(re.findall(r'(\w+) (\d+)', r.stdout.splitlines()[-1]))
            self.assertEqual(int(m['kept']), keys)
            self.assertEqual(int(m['whole']), keys)   # the other pictures: one ChaCha20 block each
            self.assertEqual(int(m['bad']), 0)
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
