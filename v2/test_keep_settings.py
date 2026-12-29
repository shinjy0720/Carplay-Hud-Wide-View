#!/usr/bin/env python3
"""The user's settings over an update: a second turn-by-turn install with the patched carplay-advanced.sh (v2/patch20.py INST), run in
upstream's own fake head unit (tests/test_installer.py), under sh and ksh.

    UPSTREAM=<patched 2.0 tree> python3 v2/test_keep_settings.py

A kept file must also mean the same in the new version. MEANING pins what each menu file and each of its values does: when a change of
menu20.py makes test_meaning_unchanged fail, add new values freely, but give a file whose old value now means something else a new
name (its old one is then ignored), and only then update MEANING."""
import os
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UP = Path(os.environ.get('UPSTREAM', '/tmp/b20')).resolve()
sys.path[:0] = [str(HERE), str(UP / 'tests')]
import menu20  # noqa: E402
import test_installer as up  # noqa: E402

NOT_KEPT = {'screen_probe'}  # menu rows that start off again: the recording for the logs
MEANING = {
    'wideview_off': 'Wide View picture', '+hud_shiftview': 'RPM gauge (this screen only)',
    'hud_mode_word_off': 'Mode word on the divider (mid / green / sports)', 'kombi_sli_off': 'Cluster speed limit',
    'kombi_more_off': 'Cluster hidden items (current consumption ...)', '+screen_probe': 'Record the whole app screen (logs)',
    'hud_lanes_off': 'Lane guidance', 'hud_adas_off': 'Speed cameras and zones', 'hud_eta_off': 'Arrival time and distance',
    'hud_gear_off': 'Gear (S and M always, others 4 s)', 'hud_blink_off': 'Green blink near the turn',
    'hud_glow_off': 'Arrow glow (colour by distance)', 'hud_next_off': 'Next turn', 'hud_song_off': 'Song title on a change',
    'hud_climate_off': 'Climate on a change', 'hud_tacho_off': 'Rev counter in Sport mode',
    'free_adas_off': 'Speed cameras and zones (no route)', 'free_gear_off': 'Gear (no route)', 'hud_car_move_off': 'Car moves (no route)',
    'hud_offnavi_off': 'Street (no route)', 'free_drive_off': 'Drive time (no route)', 'free_song_off': 'Song title on a change (no route)',
    'free_climate_off': 'Climate on a change (no route)', 'free_tacho_off': 'Rev counter in Sport mode (no route)',
}
VALUES = {
    'wideview_car': {'None': 'Song now (always)',
                     'chg': 'Song now (on a change)',
                     'nil': 'Nothing',
                     'f56': '3-door (F56)',
                     'f55': '5-door (F55)',
                     'f57': 'Convertible (F57)',
                     'f54': 'Clubman (F54)',
                     'f60': 'Countryman (F60)'},
    'wideview_theme': {'0': 'Plain',
                       '1': 'Winter - snowy town',
                       '2': 'Winter - Westminster',
                       '3': 'Spring - Tokyo',
                       '4': 'Spring - cherry blossom hanok',
                       '5': 'Summer - beach',
                       '6': 'Summer - New York',
                       '7': 'Autumn - ginkgo park',
                       '8': 'Autumn - countryside'},
    'wideview_tag': {'3': 'Nothing', '0': 'Made by. Musthav', '1': 'MINI. NOT NORMAL', '2': 'MINI. BIG LOVE'},
    'hud_shift': {'0': 'Off', '1': '5000 rpm', '2': '5500 rpm', '3': '6000 rpm', '4': '6500 rpm'},
    'hud_car_move_min': {'1': '1 min', '2': '2 min', '3': '3 min', '4': '4 min', '5': '5 min'},
    'wideview_color_f56': {'1': 'chili_red',
                           '2': 'british_racing_green',
                           '3': 'pepper_white',
                           '4': 'volcanic_orange',
                           '5': 'electric_blue',
                           '6': 'moonwalk_grey',
                           '7': 'thunder_grey',
                           '8': 'white_silver',
                           '9': 'solaris_orange',
                           '10': 'emerald_grey',
                           '11': 'rebel_green',
                           '12': 'rooftop_grey',
                           '13': 'zesty_yellow',
                           '14': 'island_blue',
                           '15': 'nanuq_white'},
    'wideview_color_f55': {'1': 'chili_red',
                           '2': 'british_racing_green',
                           '3': 'pepper_white',
                           '4': 'moonwalk_grey',
                           '5': 'electric_blue',
                           '6': 'melting_silver',
                           '7': 'thunder_grey',
                           '8': 'rooftop_grey',
                           '9': 'nanuq_white'},
    'wideview_color_f57': {'1': 'caribbean_aqua',
                           '2': 'zesty_yellow',
                           '3': 'deep_laguna',
                           '4': 'chili_red',
                           '5': 'british_racing_green',
                           '6': 'pepper_white',
                           '7': 'moonwalk_grey',
                           '8': 'island_blue',
                           '9': 'white_silver'},
    'wideview_color_f54': {'1': 'pure_burgundy',
                           '2': 'indian_summer_red',
                           '3': 'digital_blue',
                           '4': 'melting_silver',
                           '5': 'chili_red',
                           '6': 'british_racing_green',
                           '7': 'pepper_white',
                           '8': 'moonwalk_grey',
                           '9': 'thunder_grey',
                           '10': 'white_silver'},
    'wideview_color_f60': {'1': 'chestnut',
                           '2': 'sage_green',
                           '3': 'light_white',
                           '4': 'island_blue',
                           '5': 'momentum_grey',
                           '6': 'chili_red',
                           '7': 'thunder_grey',
                           '8': 'moonwalk_grey',
                           '9': 'melting_silver',
                           '10': 'rebel_green'},
}


def values():
    """The choices kept as a value in a file: what each value stands for (the English label)."""
    out = {
        'wideview_car': {str(m[0]): m[1] for m in menu20.MIDS},
        'wideview_theme': {str(t[0]): t[1] for t in menu20.THEMES},
        'wideview_tag': {str(t[0]): t[1] for t in menu20.TAGS},
        'hud_shift': {str(s[0]): s[1] for s in menu20.SHIFTS},
        'hud_car_move_min': {str(m[0]): m[1] for m in menu20.MOVES},
    }
    for car in menu20.CAR_ORDER:
        out['wideview_color_' + car] = {str(j + 1): p['file'] for j, p in enumerate(menu20.PAINTS[car]['paints'])}
    return out


class Meaning(unittest.TestCase):
    def test_meaning_unchanged(self):
        now = {r[0]: r[1] for r in menu20.ROWS}
        for f, what in MEANING.items():
            self.assertEqual(now.get(f), what, f)
        self.assertEqual(set(now) - set(MEANING), set(), 'new menu rows: add them to MEANING')
        for f, want in VALUES.items():
            got = values()[f]
            for v, what in want.items():
                self.assertEqual(got.get(v), what, '%s = %s' % (f, v))
            self.assertEqual(set(got) - set(want), set(), '%s: new values: add them to VALUES' % f)


class KeepSettings(up.Base, unittest.TestCase):
    SHELL = '/bin/sh'

    def update(self, files):
        """An install, the user's settings written as the menu does, then an update; returns (settings folder, output)."""
        self.run_script('install', '--kind', 'id6', '--mode', 'hud')
        s = self.p['SETTINGS']
        for n, v in files.items():
            (s / n).write_text(v)
        self.pl = self.payload(b'next')
        out = self.run_script('install', '--kind', 'id6', '--mode', 'hud')
        self.assertIn('SUCCESS: install completed', out)
        return s, out

    def test_every_menu_setting_is_kept(self):
        rows = {r[0].lstrip('+') for r in menu20.ROWS} - NOT_KEPT
        files = {n: '1' for n in rows}
        files.update({f: v for f, vals in values().items() for v in [sorted(k for k in vals if k != 'None')[-1]]})
        files.update(scam_off='1', hud_car='mini')
        s, _ = self.update(files)
        for n, v in files.items():
            self.assertTrue((s / n).is_file(), '%s lost' % n)
            self.assertEqual((s / n).read_text(), v, n)

    def test_recordings_and_guard_marks_start_anew(self):
        files = dict.fromkeys(('screen_probe', 'route_capture', 'safe_mode', 'boot_strikes', 'boot_pending', 'fullscreen'), '1')
        s, _ = self.update(files)
        self.assertEqual([n for n in files if (s / n).exists()], [])

    def test_wide_view_off_by_the_user_stays_off(self):
        s, _ = self.update({'wideview_off': '1'})
        self.assertTrue((s / 'wideview_off').exists())

    def test_wide_view_off_by_the_guard_gets_a_try(self):
        s, out = self.update({'wideview_off': '1', 'wv_guard_off': '2', 'wideview_theme': '3'})
        self.assertFalse((s / 'wideview_off').exists())
        self.assertFalse((s / 'wv_guard_off').exists())
        self.assertEqual((s / 'wideview_theme').read_text(), '3')
        self.assertIn('turned off by the bootloop guard', out)

    def test_defaults_stay_defaults(self):
        s, _ = self.update({})
        self.assertEqual([f.name for f in s.iterdir() if f.name.startswith(('wideview_', 'free_'))], [])


@unittest.skipUnless(shutil.which('ksh'), 'no ksh')
class KeepSettingsKsh(KeepSettings):
    SHELL = shutil.which('ksh')


if __name__ == '__main__':
    unittest.main()
