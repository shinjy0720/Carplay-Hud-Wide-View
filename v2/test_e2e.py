#!/usr/bin/env python3
"""Wide View on 2.0, end to end on the PC: the patched rghook.c (route messages and the song in), rgchs.c's worker, v2/rgwide.cpp and
the clusterhud client library, against clusterhud's own host service with its null back end in the MINI F5x HUD family. The service's
log shows what would go to the HUD: our picture as show_bitmap in the HUD's MAP area (d=1 a=2), 248 x 116 at 0,0.

    UPSTREAM=<patched 2.0 tree> CLUSTERHUD_SRC=<clusterhud checkout> python3 v2/test_e2e.py

It reuses the upstream test's harness and message builders (tests/test_rgchs.py of the patched tree).
"""
import importlib.util
import os
import re
import subprocess
import sys
import time
import unittest
from pathlib import Path

UP = Path(os.environ.get('UPSTREAM', '/tmp/b20')).resolve()
spec = importlib.util.spec_from_file_location('test_rgchs', UP / 'tests' / 'test_rgchs.py')
T = importlib.util.module_from_spec(spec)
spec.loader.exec_module(T)

# the upstream harness, plus the song: "msg 5001 <hex>" goes to on_np (rghook.c's NowPlayingUpdate reader)
HARNESS = T.E2E_HARNESS.replace('      on_rg(mid, b, n);', '      if (mid == 0x5001) on_np(b, n); else on_rg(mid, b, n);')
if 'int spawnle(' not in HARNESS:  # upstream 2.0.0-beta.16's harness has its own
    HARNESS = HARNESS.replace('int main(void) {', '#ifndef __APPLE__\nint spawnle(int m, const char *p, const char *a, ...) { return -1; }  /* QNX only (the watcher: off here) */\n#endif\nint main(void) {', 1)
assert HARNESS != T.E2E_HARNESS
# the session's route file claimed as init() does on the unit (the upstream harness sets inited = 1 and skips it: no worker on Linux)
HARNESS = HARNESS.replace('r_close = close; r_unlink = unlink; inited = 1;', 'r_close = close; r_unlink = unlink; inited = 1; { extern int rename(const char *, const char *); r_rename = rename; } rg_clear();', 1)
assert 'rg_clear();\n' in HARNESS or 'rg_clear();' in HARNESS


def np_msg(title, artist):
    attrs = T.tlv(1, title.encode() + b'\0') + T.tlv(12, artist.encode() + b'\0')
    return T.tlv(0, attrs)


SHOW = re.compile(r'show_bitmap d=1 a=2 x=(-?\d+) y=(-?\d+) w=(\d+) h=(\d+)')


class WideView(T.EndToEnd):
    @classmethod
    def setUpClass(cls):
        import shutil
        import tempfile
        cls.tmp = tempfile.TemporaryDirectory(prefix='wv20-e2e-')
        d = Path(cls.tmp.name)
        svc = os.environ.get('CLUSTERHUD_SVC')
        if not svc:
            out = d / 'svc-out'
            subprocess.run(['make', '-C', str(T.CHS), 'OUT=%s' % out, '%s/clusterhud-svc' % out], check=True, capture_output=True)
            svc = str(out / 'clusterhud-svc')
        shutil.copy(svc, d / 'clusterhud-svc')
        cls.svc = d / 'clusterhud-svc'
        T.cc(T.CFLAGS + ['-c', '-o', str(d / 'chs.o'), str(T.ROOT / 'src/rgchs.c')])
        (d / 'h.c').write_text(HARNESS)
        T.cc(['-w', '-DRGHOOK_CHS', '-I', str(T.ROOT / 'src'), '-c', '-o', str(d / 'h.o'), str(d / 'h.c')])
        wide = d / 'rgwide.o'
        subprocess.run(['clang++', '-std=c++11', '-w', '-fno-exceptions', '-fno-rtti', '-DRGHOOK_CHS', '-I', str(T.ROOT / 'src'),
                        '-I', str(T.CHS / 'include'), '-c', '-o', str(wide), str(T.ROOT / 'src/rgwide.cpp')], check=True)
        T.cc(T.CFLAGS + ['-o', str(d / 'h'), str(d / 'h.o'), str(d / 'chs.o'), T.draw_obj(d), str(wide)] + T.client_sources()
             + ['-lpthread'])
        cls.exe = d / 'h'

    OURS = ('test_route_picture_is_one_bitmap_in_the_junction_view', 'test_guidance_drawing_left_alone_while_wide_view_holds_the_hud',
            'test_shift_gauge_alone_and_fast', 'test_no_route_picture_and_the_song', 'test_switched_off_leaves_the_plain_drawing',
            'test_no_route_camera_and_road_from_the_hmi_files', 'test_crash_loop_turns_wide_view_off', 'test_climate_change_shows_its_row', 'test_sport_mode_rev_counter',
            'test_clean_session_end_is_not_a_crash', 'test_mini_digital_cluster_picture_on_display_0',
            'test_service_lost_session_opened_again', 'test_sport_shift_light_flashes',
            'test_gear_pops_up_for_4_seconds', 'test_camera_back_after_a_bending_ramp',
            'test_shift_light_threshold_from_the_menu', 'test_camera_kept_on_a_bend', 'test_camera_stays_until_it_is_reached', 'test_navigation_restarting_gets_the_hud')

    def setUp(self):
        super().setUp()
        try:  # the crash-loop count (rgwide.cpp crashCheck) lives in /dev/shmem: every test starts as a fresh boot
            os.unlink('/dev/shmem/carplaymenu-wvstart')
        except OSError:
            pass
        if self._testMethodName not in self.OURS:  # upstream's own tests: with Wide View switched off, 2.0 is as it was
            (self.dir / 'wideview_off').write_text('1\n')

    def shows(self, text):
        return [tuple(int(x) for x in m) for m in SHOW.findall(text)]

    def test_route_picture_is_one_bitmap_in_the_junction_view(self):
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5202, T.maneuver(1, 2, 'Ring Road', 90, 300))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m', rem=4300))
        text = self.wait_log(lambda t: self.shows(t))
        self.assertEqual(self.shows(text)[0], (0, 0, 248, 116))            # the junction view's own box, never x = -158
        rg = self.rglog()
        self.assertIn('wide view: HUD MAP claimed: 0', rg)
        self.assertIn('wide view: picture 1 (route', rg)
        n = len(self.shows(text))
        self.msg(0x5201, T.update(idx=0, metres=300, text='300 m'))     # another distance: another picture
        self.wait_log(lambda t: len(self.shows(t)) > n)

    def test_service_lost_session_opened_again(self):
        # 0.2.0-beta.28 (car 12/16: the service stopped answering 6 min in, the worker stopped, the HUD stayed empty): the session is
        # opened again and the picture comes back once a service answers
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m', rem=4300))
        self.wait_log(lambda t: self.shows(t))
        self.procs[0].kill()  # gone, and nobody starts it again (a running one the client library reconnects by itself: RESTARTED)
        self.procs[0].wait()
        self.wait_rglog(lambda r: 'the session opened again (1 of 6)' in r, timeout=30)
        n = len(self.shows(self.log.read_text()))
        self.start_service()
        self.msg(0x5201, T.update(idx=0, metres=300, text='300 m'))
        self.wait_log(lambda t: len(self.shows(t)) > n, timeout=15)
        self.assertNotIn('stopping;', self.rglog())

    def test_sport_shift_light_flashes(self):
        # 0.2.0-beta.29 (the user: flash in the shift zone): Sport at 6400 rpm (default 6000) -> pictures marked shift, the lit and the
        # unlit phase in turn (each a picture of its own); at 3000 rpm no shift
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-drive'
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        import threading
        import time
        rpm = [6400]
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                f.write_text('drv1 %u 1 %u\n' % (seq, rpm[0]))
                seq += 1
                time.sleep(0.2)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: len(re.findall(r'picture \d+ \(route[^)]*, rpm, shift', r)) >= 2, timeout=12)
        rpm[0] = 3000
        time.sleep(1.5)
        n = len(re.findall(r', rpm, shift', self.rglog()))
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*, rpm\)', r.split('rpm, shift')[-1]), timeout=8)
        time.sleep(1.0)
        self.assertEqual(len(re.findall(r', rpm, shift', self.rglog())), n)

    def test_gear_pops_up_for_4_seconds(self):
        # 0.2.0-beta.35 (the user's design): the gear's raw byte in the drive file (05/00 228: 3 P, 2 R) -> a picture with the gear box,
        # gone again 4 s after the change; a value not in the table (7) shows as its number
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-drive'
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        import threading
        import time
        gear = [3]
        sm = [0]
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                f.write_text('drv1 %u 0 0 %u %u\n' % (seq, gear[0], sm[0]))
                seq += 1
                time.sleep(0.2)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*, gear P\)', r), timeout=12)
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*\)', r.split('gear P)')[-1]), timeout=8)  # 4 s on: gone
        gear[0] = 2
        self.wait_rglog(lambda r: re.search(r', gear R\)', r), timeout=8)
        gear[0] = 15
        self.wait_rglog(lambda r: 'wide view: gear 15 (not known yet' in r, timeout=8)  # (pictures past the third are not logged)
        gear[0] = 7  # beta.46 (car 12/17): 4 + n = the forward gear n; beta.47: D once, from the lever
        self.wait_rglog(lambda r: 'wide view: gear 7: forward, gear 3 engaged' in r, timeout=8)
        gear[0] = 5  # stopping: the first gear again, no D again (the gear in the log)
        self.wait_rglog(lambda r: 'wide view: gear 5: forward, gear 1 engaged' in r, timeout=8)
        sm[0] = 1  # beta.62: S from the HMI (EGS 401d / 4025 through the tunnel), then M after a paddle, then D again
        self.wait_rglog(lambda r: 'wide view: gear S (gear 1)' in r, timeout=8)
        sm[0] = 2
        self.wait_rglog(lambda r: 'wide view: gear M (gear 1)' in r, timeout=8)
        gear[0] = 6
        self.wait_rglog(lambda r: 'wide view: gear 6: forward, gear 2 engaged' in r, timeout=8)
        sm[0] = 0
        self.wait_rglog(lambda r: 'wide view: gear out of S / M (gear 2)' in r, timeout=8)

    def test_shift_light_threshold_from_the_menu(self):
        # the user (12/17): the menu's 5000 rpm did not flash at 5200 rpm. hud_shift "1" = 5000 rpm: 5200 rpm flashes
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        (self.dir / 'hud_shift').write_text('1')
        f = shm / 'carplaymenu-drive'
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        import threading
        import time
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                f.write_text('drv1 %u 1 5200\n' % seq)
                seq += 1
                time.sleep(0.2)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*, rpm, shift', r), timeout=12)

    def test_mini_digital_cluster_picture_on_display_0(self):
        # 0.2.0-beta.21: the MINI digital cluster (family mini-digital) has no HUD display in the service; its one HUD terminal (82/00,
        # display 0) feeds the windshield HUD, so the picture goes to display 0's MAP and the plain GUIDANCE drawing leaves it alone
        self.env['CHS_NULL_FAMILY'] = 'mini-digital'
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m', rem=4300))
        show0 = re.compile(r'show_bitmap d=0 a=2 x=(-?\d+) y=(-?\d+) w=(\d+) h=(\d+)')
        text = self.wait_log(lambda t: show0.findall(t))
        self.assertEqual(tuple(int(x) for x in show0.findall(text)[0]), (0, 0, 248, 116))
        rg = self.rglog()
        self.assertIn("the picture goes there", rg)
        self.assertIn('wide view: HUD MAP claimed: 0 (family mini-digital', rg)
        self.send('sleep 1500')
        self.msg(0x5201, T.update(idx=0, metres=350, text='350 m'))
        self.send('sleep 1500')
        after = self.log.read_text().split('show_bitmap d=0 a=2', 1)[1]
        self.assertNotIn('show_drawing d=0 a=0', after)                    # the arrow drawing stays off while the picture is up

    def test_guidance_drawing_left_alone_while_wide_view_holds_the_hud(self):
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_log(lambda t: self.shows(t))
        self.send('sleep 1500')
        self.msg(0x5201, T.update(idx=0, metres=350, text='350 m'))
        self.send('sleep 1500')
        text = self.log.read_text()
        after = text.split('show_bitmap d=1 a=2', 1)[1]
        self.assertNotIn('show_drawing d=1 a=0', after)                    # no HUD GUIDANCE drawing after ours went up

    def test_no_route_picture_and_the_song(self):
        self.start_service()
        self.start_client()
        self.msg(0x5001, np_msg('First Song', 'Somebody'))                 # the session's first song: not announced
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))        # a route message starts the worker (as rgc_kick)
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_log(lambda t: self.shows(t))
        self.msg(0x5201, T.update(state=0, idx=0, metres=0, text=''))     # the route ends: after the 8 s gap, the no-route picture
        self.wait_rglog(lambda r: 'picture 3 (no route' in r or 'picture 2 (no route' in r, timeout=14)
        self.msg(0x5001, np_msg('Next Song (feat. Guest) [Live]', 'Band'))
        self.wait_rglog(lambda r: 'song changed: "Next Song (feat. Guest) [Live]"' in r)

    def test_switched_off_leaves_the_plain_drawing(self):
        (self.dir / 'wideview_off').write_text('1\n')
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        text = self.wait_log(lambda t: 'show_drawing d=1 a=0' in t)
        self.assertFalse(self.shows(text))

    def test_no_route_camera_and_road_from_the_hmi_files(self):
        # the HMI's files (patch20.py wvPosSeen / wvGpsSeen) as on the unit, a camera list, and (1.1.9) the screen reader's camera 445 m ahead
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        sys.path.insert(0, os.environ.get('ADAS_TOOLS', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'adas')))
        import build_camera_db as B
        (self.dir / 'cameras.bin').write_bytes(B.build(B.demo(), 0.02))
        (self.dir / 'debug_log').write_text('')  # 1.1.22: the camera list's lines only with debug_log
        (shm / 'carplaymenu-pos').write_bytes('pos1\n서울특별시\n중구\n태평로1가\n세종대로\n.\n'.encode())
        stop = [False]
        import threading

        def feed():  # the GPS once a second (c17), driving north at 50 km/h
            seq = 1
            while not stop[0]:
                (shm / 'carplaymenu-gps').write_text('gps1 %u 3757050 12697800 0 50 4 1\n' % seq)
                # 1.1.9: cameras come from the app's screen only: the reader's line, a new one each time (box camera, 60, 445 m)
                (shm / 'carplay-screencam').write_text('scam1 %u %u 1 60 445 1022 104 94 3000 2 -1\n' % (seq, seq * 500))
                seq += 1
                import time
                time.sleep(0.5)
        t = threading.Thread(target=feed, daemon=True)
        t.start()
        try:
            self.start_service()
            self.start_client()
            self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
            self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
            self.wait_log(lambda t: self.shows(t))
            self.msg(0x5201, T.update(state=0, idx=0, metres=0, text=''))
            r = self.wait_rglog(lambda r: re.search(r'picture \d+ \(no route[^)]*camera[^)]*road', r), timeout=14)
            self.assertIn('camera list cameras.bin: 6 cameras', r)
        finally:
            stop[0] = True
            for f in ('carplaymenu-pos', 'carplaymenu-gps', 'carplay-screencam'):
                try:
                    (shm / f).unlink()
                except OSError:
                    pass

    def test_camera_back_after_a_bending_ramp(self):
        # beta.41 (the user 12/17: a merge lane, the merge, a right turn: the camera went and never came back): on a ramp the straight
        # distance to the camera grows for a while (550 -> 650 m here); that is not passing it (it was never within 80 m): hidden for
        # now, and up again on the way closer (300 m), not skipped for 2 minutes
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        sys.path.insert(0, os.environ.get('ADAS_TOOLS', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'adas')))
        import build_camera_db as B
        (self.dir / 'cameras.bin').write_bytes(B.build(B.demo(), 0.02))
        (self.dir / 'debug_log').write_text('')  # 1.1.22: the camera list's lines only with debug_log  # the first: 37.5745, 126.978, limit 60, facing north
        import threading
        import time
        lat = [3756950]
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                (shm / 'carplaymenu-gps').write_text('gps1 %u %u 12697800 0 50 4 1\n' % (seq, lat[0]))
                seq += 1
                time.sleep(0.3)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.addCleanup(lambda: (shm / 'carplaymenu-gps').unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'camera up: 5\d\d m, limit 60', r), timeout=14)
        lat[0] = 3756850  # the ramp bends away: 650 m
        r = self.wait_rglog(lambda r: 'camera gone' in r, timeout=8)
        self.assertIn('moving away while still far', r)
        lat[0] = 3757150  # closer again: 300 m
        r = self.wait_rglog(lambda r: re.search(r'camera up: 3\d\d m, limit 60', r), timeout=8)
        self.assertNotIn('not shown: passed', r)

    def test_camera_kept_on_a_bend(self):
        # beta.45 (the user 12/17: the camera warning went before the camera, the turn's distance back up beside the arrow): on a bend
        # the camera ahead sits off the straight line (here 130 m to the side at 360 m): the tight side filter for new cameras dropped
        # it. A camera already up stays while it is still ahead (not passed, not moving away)
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        sys.path.insert(0, os.environ.get('ADAS_TOOLS', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'adas')))
        import build_camera_db as B
        (self.dir / 'cameras.bin').write_bytes(B.build(B.demo(), 0.02))
        (self.dir / 'debug_log').write_text('')  # 1.1.22: the camera list's lines only with debug_log  # the first: 37.5745, 126.978, limit 60, facing north
        import threading
        import time
        pos = [(3757000, 12697800)]
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                (shm / 'carplaymenu-gps').write_text('gps1 %u %u %u 0 50 4 1\n' % (seq, pos[0][0], pos[0][1]))
                seq += 1
                time.sleep(0.3)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.addCleanup(lambda: (shm / 'carplaymenu-gps').unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'camera up: [45]\d\d m, limit 60', r), timeout=14)
        pos[0] = (3757130, 12697650)  # on the bend: 320 m ahead, 130 m to the side
        time.sleep(3)
        self.assertNotIn('camera gone', self.rglog())
        pos[0] = (3757350, 12697800)  # back on its line, 100 m before it
        time.sleep(1.5)
        self.assertNotIn('camera gone', self.rglog())
        pos[0] = (3757520, 12697800)  # past it: behind, gone
        self.wait_rglog(lambda r: 'camera gone' in r, timeout=6)

    def test_camera_stays_until_it_is_reached(self):
        # beta.55 (the user's video 12/18: the camera went at "50 m", before the camera): under 25 m the distance rounded to 0, which
        # hides it. Now 10 m steps under 100 m and never 0: 15 m before it, it is still up; past it, gone
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        sys.path.insert(0, os.environ.get('ADAS_TOOLS', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'adas')))
        import build_camera_db as B
        (self.dir / 'cameras.bin').write_bytes(B.build(B.demo(), 0.02))
        (self.dir / 'debug_log').write_text('')  # 1.1.22: the camera list's lines only with debug_log  # the first: 37.5745, 126.978, limit 60, facing north
        import threading
        import time
        pos = [(3757000, 12697800)]
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                (shm / 'carplaymenu-gps').write_text('gps1 %u %u %u 0 50 4 1\n' % (seq, pos[0][0], pos[0][1]))
                seq += 1
                time.sleep(0.3)
        threading.Thread(target=feed, daemon=True).start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.addCleanup(lambda: (shm / 'carplaymenu-gps').unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'camera up: [45]\d\d m, limit 60', r), timeout=14)
        for lat in (3757400, 3757425, 3757436, 3757442):  # about 55, 28, 15 and 9 m before it
            pos[0] = (lat, 12697800)
            time.sleep(1.2)
            self.assertNotIn('camera gone', self.rglog(), 'gone %u units before the camera' % (3757450 - lat))
        pos[0] = (3757520, 12697800)  # past it: gone
        self.wait_rglog(lambda r: 'camera gone' in r, timeout=6)

    def test_navigation_restarting_gets_the_hud(self):
        # beta.46 (12/17, a tester's MINI: the BMW navigation went back to "starting" a while after each start with the engine running):
        # the BMW navigation setting its HUD up again and again (the HMI's hudsetup count) is a restarting navigation: the third claim-again
        # within 3 min leaves the HUD to it (released) for 2 min (1.0.21; was 5 min, then until the ignition). A claim-again soon after the last waits 30 s, not 4 s
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        import time
        f = shm / 'carplaymenu-hudsetup'
        f.write_text('hs1 1\n')
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: 'HUD MAP claimed: 0' in r, timeout=12)
        time.sleep(1.2)
        f.write_text('hs1 2\n')  # the first set-up: claimed again after 4 s
        self.wait_rglog(lambda r: r.count('the HUD claimed again') == 1, timeout=9)
        f.write_text('hs1 3\n')  # the second, soon after: 30 s
        time.sleep(10)
        self.assertEqual(self.rglog().count('the HUD claimed again'), 1)
        self.wait_rglog(lambda r: r.count('the HUD claimed again') == 2, timeout=26)
        f.write_text('hs1 4\n')  # the third within 3 min: left to the navigation
        self.wait_rglog(lambda r: 'the HUD left to it for 2 min' in r, timeout=36)
        n = self.rglog().count('HUD MAP claimed')
        time.sleep(4)
        self.assertEqual(self.rglog().count('HUD MAP claimed'), n)  # nothing claimed while it yields

    def test_crash_loop_turns_wide_view_off(self):
        # four Wide View starts in a row, each within 90 s, none a minute long: this start stays off (the plain 2.0 drawing)
        import time
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-wvstart'
        f.write_text('wvstart 4 %u\n' % ((int(time.monotonic() * 1000) - 5000) & 0xffffffff))
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        text = self.wait_log(lambda t: 'show_drawing d=1 a=0' in t)
        self.assertFalse(self.shows(text))
        self.assertIn('wide view: OFF until the next boot', self.rglog())

    def test_clean_session_end_is_not_a_crash(self):
        # beta.15: a session that ends as sessions do (the destructor: rgc_finish) puts the crash-loop count back to 0, so a few failed
        # connections in a row no longer turn Wide View off for the whole boot
        import time
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-wvstart'
        f.write_text('wvstart 3 %u\n' % ((int(time.monotonic() * 1000) - 5000) & 0xffffffff))
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_log(lambda t: self.shows(t))
        self.assertTrue(f.read_text().startswith('wvstart 4 '))          # this start counted
        self.send('exit')
        deadline = time.time() + 5
        while time.time() < deadline and not f.read_text().startswith('wvstart 0 '):
            time.sleep(0.1)
        self.assertTrue(f.read_text().startswith('wvstart 0 '), f.read_text())

    def test_climate_change_shows_its_row(self):
        # the HMI's climate file (clim1): the first one seen is the state, a new seq the change -> the climate row for 4 s
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-climate'
        f.write_text('clim1 1 240 230 1 1 3 1 0 1\n')
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_log(lambda t: self.shows(t))
        import time
        time.sleep(1.5)
        self.assertIsNone(re.search(r'picture \d+ \(route[^)]*climate', self.rglog()))  # the state at the start: no row
        f.write_text('clim1 2 245 230 1 1 3 2 0 1\n')
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*climate', r), timeout=8)

    def test_sport_mode_rev_counter(self):
        # the HMI's drive file (drv1): Sport on -> the rev counter row; a stale file (no new seq for 2 s) -> back to the next turn
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-drive'
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        import threading
        import time
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                f.write_text('drv1 %u 1 %u\n' % (seq, 2000 + seq * 100 % 3000))
                seq += 1
                time.sleep(0.2)
        t = threading.Thread(target=feed, daemon=True)
        t.start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: re.search(r'picture \d+ \(route[^)]*, rpm', r), timeout=8)


    def test_shift_gauge_alone_and_fast(self):
        # 1.0.11: hud_shiftview -> the whole picture is the shift gauge, in every mode (Mid here), a route or not; the revs changing
        # every 20 ms -> a new picture each time the HUD is free (the null back end sends no BITMAP_FREE: one per 1.5 s here; on the
        # car 200-400 ms, the worker every 40 ms meanwhile)
        shm = Path('/dev/shmem')
        try:
            shm.mkdir(exist_ok=True)
        except OSError:
            self.skipTest('no /dev/shmem on this PC (needs root)')
        f = shm / 'carplaymenu-drive'
        self.addCleanup(lambda: f.unlink(missing_ok=True))
        (self.dir / 'hud_shiftview').write_text('1\n')
        import threading
        import time
        stop = [False]

        def feed():
            seq = 1
            while not stop[0]:
                f.write_text('drv1 %u 0 %u 8 0\n' % (seq, 1500 + (seq * 37) % 5500))
                seq += 1
                time.sleep(0.02)
        t = threading.Thread(target=feed, daemon=True)
        t.start()
        self.addCleanup(lambda: stop.__setitem__(0, True))
        self.start_service()
        self.start_client()
        self.msg(0x5202, T.maneuver(0, 1, 'Main Street', -90, 800))
        self.msg(0x5201, T.update(idx=0, metres=450, text='450 m'))
        self.wait_rglog(lambda r: 'shift gauge' in r, timeout=8)
        n0 = len(self.shows(self.log.read_text() if self.log.exists() else ""))
        time.sleep(3)
        n1 = len(self.shows(self.log.read_text() if self.log.exists() else ""))
        self.assertGreaterEqual(n1 - n0, 1, 'no new picture in 3 s')
        self.assertNotIn('picture 2 (route)', self.rglog())


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]] + sys.argv[1:], verbosity=2)
