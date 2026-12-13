import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'renderer'))
from names import clean_name, first_direction, fit_name, is_distance  # noqa: E402


class Names(unittest.TestCase):
    def test_distance_strings_are_not_names(self):
        for t in ('52m', '325m', '1.5km', '14m', '1km', ' 6.3km '):
            self.assertTrue(is_distance(t), t)
            self.assertEqual(clean_name(t), '')
        for t in ('서부간선로 방면', '분기 후 합류', '목적지', '양평로21다길 방면'):
            self.assertFalse(is_distance(t), t)
            self.assertEqual(clean_name(t), t)

    def test_arrival_is_always_dochak(self):
        self.assertEqual(clean_name('14m', 'arrive'), '도착')
        self.assertEqual(clean_name('목적지', 'arrive'), '도착')

    def test_first_direction(self):
        self.assertEqual(first_direction('한국지역난방공사, 고양벤처타운 방면'), '한국지역난방공사 방면')
        self.assertEqual(first_direction('의정부, 판교 방면'), '의정부 방면')
        self.assertEqual(first_direction('호수로 방면'), '호수로 방면')

    def test_fit_order(self):
        w = lambda t, s: len(t) * s  # a monospace stand-in
        self.assertEqual(fit_name('호수로 방면', 200, w), ('호수로 방면', 18))
        t, s = fit_name('한국지역난방공사, 고양벤처타운 방면', 150, w)
        self.assertEqual(t, '한국지역난방공사 방면')
        t, s = fit_name('한국지역난방공사, 고양벤처타운 방면', 60, w)
        self.assertTrue(t.endswith('…') and s == 12)


if __name__ == '__main__':
    unittest.main()
