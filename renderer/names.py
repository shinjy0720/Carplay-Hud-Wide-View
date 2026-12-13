"""Maneuver name rules, taken from real CarPlay route guidance logs (KakaoNavi, iAP2 0x5202 field 2).

What the app sends as a maneuver's name:
  * a direction:            "서부간선로 방면", "강변북로(일산) 방면"
  * several directions:      "의정부, 판교 방면", "한국지역난방공사, 고양벤처타운 방면"
  * an instruction:          "분기 후 합류", "목적지"
  * a distance, not a name:  "52m", "325m", "1.5km"   (about half of the maneuvers)
  * the arrival maneuver (type 10) carries a distance too: "14m"
The current road (0x5201 field 3) was never sent.
"""
import re

ARRIVE_TYPES = {10, 12, 24, 25}          # iAP2 maneuver types that end the route
ARRIVE_LABEL = '도착'
_DIST = re.compile(r'^\s*\d+(?:[.,]\d+)?\s*(?:m|km|mi|ft|yd)\s*$', re.I)


def is_distance(text):
    return bool(_DIST.match(text or ''))


def clean_name(raw, kind=None):
    """the text to draw for a maneuver: '' when the app sent no real name."""
    if kind == 'arrive':
        return ARRIVE_LABEL
    raw = (raw or '').strip()
    if is_distance(raw):
        return ''
    return raw


def first_direction(name):
    """'한국지역난방공사, 고양벤처타운 방면' -> '한국지역난방공사 방면' (keeps the first destination of a sign)."""
    if ',' not in name:
        return name
    head = name.split(',')[0].strip()
    return head + (' 방면' if name.rstrip().endswith('방면') else '')


def fit_name(name, maxw, measure, sizes=(18, 17, 16, 15, 14, 13, 12), full_min=14):
    """the whole name down to full_min px; then the first direction only at any size; then '…'.
    measure(text, size) -> width in px."""
    short = first_direction(name)
    tries = [(name, [s for s in sizes if s >= full_min])]
    if short != name:
        tries.append((short, list(sizes)))
    tries.append((name, [s for s in sizes if s < full_min]))
    for cand, ss in tries:
        for s in ss:
            if measure(cand, s) <= maxw:
                return cand, s
    s = sizes[-1]
    t = first_direction(name)
    while t and measure(t + '…', s) > maxw:
        t = t[:-1]
    return t.rstrip() + '…', s
