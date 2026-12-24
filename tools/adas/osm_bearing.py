#!/usr/bin/env python3
"""Fill in the direction (bearing) of the speed cameras in cameras.bin from OpenStreetMap roads.

The Korean public camera list has no direction. This tool puts each camera on the nearest OSM road and,
only where the answer is clear, writes that road's driving direction into the camera's bearing field
(degrees, 0 = north, clockwise). Everything else keeps 65535 (unknown), which the HUD treats exactly as
before (no direction check).

A bearing is written only when:
  - the nearest drivable road is one-way (oneway=yes/-1, motorway, roundabout) and lies within --max-dist m, and
  - no road that can be driven the other way (a two-way road, or the opposite carriageway) lies within
    --margin m more than that nearest road.
So divided roads (carriageways drawn separately in OSM) and one-way streets get a direction; ordinary two-way
roads and unclear spots (cameras in a median, at junctions of opposite one-ways) stay unknown.

The HUD accepts a camera when the car's heading is within 90 degrees of its bearing (rgadas.h dir_deg 90), so only
cameras on the opposite carriageway are dropped.

Usage:
  python3 osm_bearing.py --osm south-korea-latest.osm.pbf --db cameras.bin --out cameras.bin [--stats stats.txt]

Map data (c) OpenStreetMap contributors, ODbL. The bearings written here are derived from it.
"""
import argparse, math, struct, collections, sys

MAGIC_LEN = 40
BRG_UNKNOWN = 65535
DRIVABLE = {
    'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential',
    'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'living_street',
}
CELL = 0.001          # degrees, about 100 m: road segments are indexed by this grid near cameras
M_PER_DEG_LAT = 111320.0


def read_db(path):
    d = bytearray(open(path, 'rb').read())
    magic, ver, n, min_lat, min_lon, cell, cols, rows, hdr, cam_off = struct.unpack_from('<IIiiIIIIII', d, 0)
    cams = []
    for i in range(n):
        p = cam_off + i * 16
        lat, lon, lim, typ, brg, l10, sec = struct.unpack_from('<iiBBHHH', d, p)
        cams.append(dict(i=i, pos=p, lat=lat / 1e5, lon=lon / 1e5, lim=lim, typ=typ, brg=brg, l10=l10))
    return d, cams


def oneway_dir(tags):
    """+1 one-way along the node order, -1 against it, 0 two-way."""
    ow = tags.get('oneway', '')
    if ow in ('yes', 'true', '1'):
        return 1
    if ow == '-1':
        return -1
    if ow in ('no', 'false', '0', 'reversible', 'alternating'):
        return 0
    if tags.get('highway') == 'motorway' or tags.get('junction') in ('roundabout', 'circular'):
        return 1
    return 0


def bearing(lat1, lon1, lat2, lon2):
    k = math.cos(math.radians((lat1 + lat2) / 2))
    dx = (lon2 - lon1) * k
    dy = lat2 - lat1
    return (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0


def seg_dist_m(lat, lon, a, b):
    """distance in metres from (lat, lon) to segment a-b (each (lat, lon))."""
    k = math.cos(math.radians(lat)) * M_PER_DEG_LAT
    ax, ay = (a[1] - lon) * k, (a[0] - lat) * M_PER_DEG_LAT
    bx, by = (b[1] - lon) * k, (b[0] - lat) * M_PER_DEG_LAT
    vx, vy = bx - ax, by - ay
    L = vx * vx + vy * vy
    t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * vx + ay * vy) / L))
    px, py = ax + t * vx, ay + t * vy
    return math.hypot(px, py)


def angdiff(a, b):
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180.0 else d


def cell_of(lat, lon):
    return (int(math.floor(lat / CELL)), int(math.floor(lon / CELL)))


def collect_segments(osm_path, want_cells, osm_cams=None):
    """Return {cell: [(a, b, dir, way_id, class)]} for drivable road segments touching the wanted cells.
    osm_cams (list) gets the OSM speed camera nodes (lat, lon, direction tag) for checking."""
    import osmium
    segs = collections.defaultdict(list)

    class H(osmium.SimpleHandler):
        def node(self, n):
            if osm_cams is not None and n.tags.get('highway') == 'speed_camera':
                osm_cams.append((n.location.lat, n.location.lon, n.tags.get('direction', '')))

        def way(self, w):
            hw = w.tags.get('highway')
            if hw not in DRIVABLE:
                return
            tags = {k: w.tags.get(k) for k in ('highway', 'oneway', 'junction') if w.tags.get(k) is not None}
            dr = oneway_dir(tags)
            try:
                pts = [(n.location.lat, n.location.lon) for n in w.nodes]
            except osmium.InvalidLocationError:
                return
            for a, b in zip(pts, pts[1:]):
                # sample the segment every ~50 m so long segments land in every cell they cross
                n = max(1, int(math.hypot((b[0] - a[0]), (b[1] - a[1])) / (CELL / 2)))
                cells = set()
                for s in range(n + 1):
                    t = s / n
                    cells.add(cell_of(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                hit = cells & want_cells
                for c in hit:
                    segs[c].append((a, b, dr, w.id, hw))

    H().apply_file(osm_path, locations=True)
    return segs


def decide(cam, segs, max_dist, margin, near=30.0, no_links=False, info=None):
    """Bearing in whole degrees, or None. Also returns a short reason for the statistics.
    info (dict) gets the chosen road class, its distance and the distance of the nearest opposite road."""
    lat, lon = cam['lat'], cam['lon']
    c0 = cell_of(lat, lon)
    best = {}   # way id -> (dist, options)
    for dl in (-1, 0, 1):
        for dn in (-1, 0, 1):
            for a, b, dr, wid, hw in segs.get((c0[0] + dl, c0[1] + dn), ()):
                d = seg_dist_m(lat, lon, a, b)
                if d > near:
                    continue
                br = bearing(a[0], a[1], b[0], b[1])
                opts = [br] if dr == 1 else [(br + 180.0) % 360.0] if dr == -1 else [br, (br + 180.0) % 360.0]
                if wid not in best or d < best[wid][0]:
                    best[wid] = (d, opts, dr, hw)
    if not best:
        return None, 'no road within %d m' % near
    cands = sorted(best.values(), key=lambda x: x[0])
    d1, opts1, dr1, hw1 = cands[0]
    if info is not None:
        info['hw'] = hw1; info['d1'] = d1
        opp = [d for d, opts, dr, hw in cands[1:] if any(angdiff(o, opts1[0]) >= 120.0 for o in opts)]
        info['dopp'] = opp[0] if opp else -1
    if dr1 == 0:
        return None, 'nearest road is two-way'
    if d1 > max_dist:
        return None, 'nearest one-way road too far'
    if no_links and hw1.endswith('_link'):
        return None, 'nearest one-way road is a ramp'
    B = opts1[0]
    for d, opts, dr, hw in cands[1:]:
        if d > d1 + margin:
            break
        if any(angdiff(o, B) >= 120.0 for o in opts):
            return None, 'opposite direction nearby'
    return int(round(B)) % 360, 'set'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--osm', required=True)
    ap.add_argument('--db', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--stats')
    ap.add_argument('--max-dist', type=float, default=15.0)
    ap.add_argument('--margin', type=float, default=6.0)
    ap.add_argument('--no-links', action='store_true', help='leave cameras whose nearest one-way road is a ramp unknown')
    ap.add_argument('--debug-csv', help='one line per camera: lat, lon, type, bearing, reason, road class, distances')
    a = ap.parse_args()

    d, cams = read_db(a.db)
    want = set()
    for c in cams:
        c0 = cell_of(c['lat'], c['lon'])
        for dl in (-1, 0, 1):
            for dn in (-1, 0, 1):
                want.add((c0[0] + dl, c0[1] + dn))
    osm_cams = []
    segs = collect_segments(a.osm, want, osm_cams)

    why = collections.Counter()
    bytype = collections.defaultdict(collections.Counter)
    dbg = open(a.debug_csv, 'w') if a.debug_csv else None
    if dbg:
        dbg.write('lat,lon,type,limit,len10,bearing,reason,road,d1,dopp\n')
    for c in cams:
        info = {}
        brg, reason = decide(c, segs, a.max_dist, a.margin, no_links=a.no_links, info=info)
        if dbg:
            dbg.write('%.5f,%.5f,%d,%d,%d,%s,%s,%s,%.1f,%.1f\n' % (c['lat'], c['lon'], c['typ'], c['lim'], c['l10'],
                      '' if brg is None else brg, reason, info.get('hw', ''), info.get('d1', -1), info.get('dopp', -1)))
        why[reason] += 1
        bytype[c['typ']][reason] += 1
        struct.pack_into('<H', d, c['pos'] + 10, BRG_UNKNOWN if brg is None else brg)
    open(a.out, 'wb').write(bytes(d))

    # independent check: OSM speed camera nodes sit on the carriageway they watch. Snap each to its road
    # (distance about 0) and compare with the bearing given to a public-data camera within 30 m.
    chk = collections.Counter()
    pub = collections.defaultdict(list)
    for c in cams:
        b = struct.unpack_from('<H', d, c['pos'] + 10)[0]
        pub[cell_of(c['lat'], c['lon'])].append((c, b))
    for la, lo, tag in osm_cams:
        ob, _ = decide({'lat': la, 'lon': lo}, segs, 3.0, 0.0)
        if ob is None:
            chk['osm camera not on a clear one-way road'] += 1
            continue
        c0 = cell_of(la, lo)
        near = []
        for dl in (-1, 0, 1):
            for dn in (-1, 0, 1):
                for c, b in pub.get((c0[0] + dl, c0[1] + dn), ()):
                    k = math.cos(math.radians(la)) * M_PER_DEG_LAT
                    dm = math.hypot((c['lon'] - lo) * k, (c['lat'] - la) * M_PER_DEG_LAT)
                    if dm <= 30:
                        near.append((dm, b))
        if not near:
            chk['osm camera, no public camera within 30 m'] += 1
            continue
        dm, b = min(near)
        if b == BRG_UNKNOWN:
            chk['public camera unknown'] += 1
        elif angdiff(b, ob) < 60:
            chk['AGREE'] += 1
        elif angdiff(b, ob) > 120:
            chk['OPPOSITE'] += 1
        else:
            chk['other angle'] += 1
    names = {1: 'speed', 2: 'signal', 3: 'speed+signal', 4: 'section start', 5: 'section end'}
    lines = ['cameras %d, bearing set %d (%.1f %%)' % (len(cams), why['set'], 100.0 * why['set'] / max(1, len(cams)))]
    for r, n in why.most_common():
        lines.append('  %-32s %6d' % (r, n))
    for t in sorted(bytype):
        tot = sum(bytype[t].values())
        lines.append('type %d %-14s %6d, set %6d (%.1f %%)' % (t, names.get(t, '?'), tot, bytype[t]['set'], 100.0 * bytype[t]['set'] / max(1, tot)))
    lines.append('OSM speed camera nodes %d:' % len(osm_cams))
    for r, n in chk.most_common():
        lines.append('  %-44s %6d' % (r, n))
    lines.append('params: max-dist %.0f m, margin %.0f m%s; roads (c) OpenStreetMap contributors, ODbL' % (a.max_dist, a.margin, ', no ramps' if a.no_links else ''))
    text = '\n'.join(lines) + '\n'
    sys.stdout.write(text)
    if a.stats:
        open(a.stats, 'w').write(text)


if __name__ == '__main__':
    main()
