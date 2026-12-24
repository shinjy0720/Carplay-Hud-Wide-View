#!/usr/bin/env python3
"""osm_bearing.py on a small hand-made map: divided road, median, two-way road, one-way (-1) street, motorway."""
import os, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_camera_db as B

LAT0, LON0 = 37.50000, 127.00000
DLON_M = 1.0 / (111320.0 * 0.7934)   # degrees of longitude per metre at 37.5
DLAT_M = 1.0 / 111320.0

nodes = {}
def node(nid, lat, lon): nodes[nid] = (lat, lon); return nid

ways = []
# divided road: northbound carriageway at x=0, southbound at x=+22 m (drawn north -> south)
ways.append((1, [node(11, LAT0, LON0), node(12, LAT0 + 600 * DLAT_M, LON0)], {'highway': 'primary', 'oneway': 'yes'}))
ways.append((2, [node(21, LAT0 + 600 * DLAT_M, LON0 + 22 * DLON_M), node(22, LAT0, LON0 + 22 * DLON_M)], {'highway': 'primary', 'oneway': 'yes'}))
# two-way road, east-west, 2 km north
ways.append((3, [node(31, LAT0 + 2000 * DLAT_M, LON0), node(32, LAT0 + 2000 * DLAT_M, LON0 + 800 * DLON_M)], {'highway': 'secondary'}))
# one-way street drawn west -> east but oneway=-1 (traffic goes west), 4 km north
ways.append((4, [node(41, LAT0 + 4000 * DLAT_M, LON0), node(42, LAT0 + 4000 * DLAT_M, LON0 + 800 * DLON_M)], {'highway': 'residential', 'oneway': '-1'}))
# motorway without an oneway tag, drawn east -> west, 6 km north
ways.append((5, [node(51, LAT0 + 6000 * DLAT_M, LON0 + 800 * DLON_M), node(52, LAT0 + 6000 * DLAT_M, LON0)], {'highway': 'motorway'}))
# footway right next to camera F must be ignored
ways.append((6, [node(61, LAT0 + 6000 * DLAT_M + 3 * DLAT_M, LON0), node(62, LAT0 + 6000 * DLAT_M + 3 * DLAT_M, LON0 + 800 * DLON_M)], {'highway': 'footway'}))

cams = {  # name: (lat, lon, expected bearing or None)
    'A northbound': (LAT0 + 300 * DLAT_M, LON0 - 4 * DLON_M, 0),
    'B southbound': (LAT0 + 300 * DLAT_M, LON0 + 26 * DLON_M, 180),
    'C median': (LAT0 + 300 * DLAT_M, LON0 + 11 * DLON_M, None),
    'D two-way': (LAT0 + 2000 * DLAT_M + 5 * DLAT_M, LON0 + 400 * DLON_M, None),
    'E oneway -1': (LAT0 + 4000 * DLAT_M - 4 * DLAT_M, LON0 + 400 * DLON_M, 270),
    'F motorway': (LAT0 + 6000 * DLAT_M - 6 * DLAT_M, LON0 + 400 * DLON_M, 270),
    'G far': (LAT0 + 300 * DLAT_M, LON0 - 25 * DLON_M, None),
}

with tempfile.TemporaryDirectory() as t:
    osm = os.path.join(t, 'm.osm')
    with open(osm, 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6">\n')
        for nid, (la, lo) in sorted(nodes.items()):
            f.write('<node id="%d" version="1" lat="%.7f" lon="%.7f"/>\n' % (nid, la, lo))
        for wid, nds, tags in ways:
            f.write('<way id="%d" version="1">' % wid + ''.join('<nd ref="%d"/>' % n for n in nds)
                    + ''.join('<tag k="%s" v="%s"/>' % kv for kv in tags.items()) + '</way>\n')
        f.write('</osm>\n')
    names = list(cams)
    rows = [(cams[n][0], cams[n][1], 60, 1, B.BRG_UNKNOWN, 0, 0) for n in names]
    db = os.path.join(t, 'in.bin'); out = os.path.join(t, 'out.bin')
    open(db, 'wb').write(B.build(rows, 0.02))
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'osm_bearing.py'), '--osm', osm, '--db', db, '--out', out],
                       capture_output=True, text=True)
    print(r.stdout, r.stderr)
    assert r.returncode == 0
    d = open(out, 'rb').read()
    n = struct.unpack_from('<I', d, 8)[0]; cam_off = struct.unpack_from('<I', d, 36)[0]
    got = {}
    for i in range(n):
        lat, lon, lim, typ, brg, l10, sec = struct.unpack_from('<iiBBHHH', d, cam_off + 16 * i)
        got[(lat, lon)] = brg
    bad = 0
    for nme in names:
        la, lo, want = cams[nme]
        key = (int(round(la * 1e5)), int(round(lo * 1e5)))
        brg = got[key]
        ok = (brg == 65535) if want is None else (brg != 65535 and min(abs(brg - want), 360 - abs(brg - want)) <= 2)
        print('%-14s bearing %5d  want %s  %s' % (nme, brg, want, 'ok' if ok else 'BAD'))
        bad += not ok
    # everything else in the file is unchanged
    src = open(db, 'rb').read()
    diff = [i for i in range(len(d)) if d[i] != src[i] and not (i >= cam_off and (i - cam_off) % 16 in (10, 11))]
    assert not diff, diff[:10]
    assert bad == 0
    print('osm_bearing: all ok')
