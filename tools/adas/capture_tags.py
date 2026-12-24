#!/usr/bin/env python3
"""Reads the position tags of a Wide View 1.0.26+ screen capture (mainscreen.h264, menu '앱 화면 캡처 시험').

The capture keeps a keyframe of the CarPlay screen about every 2 s. Before each one the unit writes SEI NAL units
(user data unregistered, UUID "WVCAP-GPS-TAG-01") with text:
  g <ms> gps1 <seq> <lat e5> <lon e5> <heading deg> <km/h> <fix> <ignitions>   the GPS track, about every second
  k <keyframe no> <ms> gps1 ...                                                the position when that keyframe was kept
<ms> is the unit's millisecond clock; keyframe n is the n-th picture ffmpeg decodes from the file.

  python3 capture_tags.py mainscreen.h264            -> CSV of keyframes and track on stdout
  python3 capture_tags.py mainscreen.h264 --track    -> only the GPS track
"""
import csv, sys

UUID = b'WVCAP-GPS-TAG-01'


def _gps(words):
    # gps1 seq lat lon heading kmh fix ign
    if len(words) < 8 or words[0] != 'gps1':
        return None
    try:
        v = [int(w) for w in words[1:8]]
    except ValueError:
        return None
    return {'seq': v[0], 'lat': v[1] / 1e5, 'lon': v[2] / 1e5, 'heading': v[3], 'kmh': v[4], 'fix': v[5], 'ign': v[6]}


def read_tags(data):
    """Every tag in file order: {'kind': 'k'|'g', 'ms': int, 'frame': int (k only), 'gps': dict or None}."""
    out = []
    at = 0
    while True:
        i = data.find(UUID, at)
        if i < 0:
            return out
        at = i + 16
        # SEI header just before: payload type 5, one size byte
        if i < 2 or data[i - 2] != 5:
            continue
        size = data[i - 1] - 16
        text = data[i + 16:i + 16 + size].decode('ascii', 'replace')
        w = text.split()
        if not w:
            continue
        try:
            if w[0] == 'k' and len(w) >= 3:
                out.append({'kind': 'k', 'frame': int(w[1]), 'ms': int(w[2]), 'gps': _gps(w[3:])})
            elif w[0] == 'g' and len(w) >= 2:
                out.append({'kind': 'g', 'ms': int(w[1]), 'gps': _gps(w[2:])})
        except ValueError:
            pass


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    tags = read_tags(open(argv[1], 'rb').read())
    w = csv.writer(sys.stdout)
    w.writerow(['kind', 'frame', 'ms', 'lat', 'lon', 'heading', 'kmh', 'fix'])
    for t in tags:
        if '--track' in argv and t['kind'] != 'g':
            continue
        g = t['gps'] or {}
        w.writerow([t['kind'], t.get('frame', ''), t['ms'], g.get('lat', ''), g.get('lon', ''), g.get('heading', ''),
                    g.get('kmh', ''), g.get('fix', '')])


if __name__ == '__main__':
    main(sys.argv)
