"""CarPlay HUD Wide View: one 248 x 116 picture for the cluster's junction view (handle 0x13, frame 3).

Layout rules come from the reference HUD photos; name rules from real route guidance logs (names.py).

state keys:
  turn: 'left'|'right'|'straight'|'uturn'   dist: metres to the maneuver   name: junction / direction text
  lanes: [ {'dirs': ['left','straight','right'], 'rec': bool}, ... ] or None
  camera: {'limit': 60, 'dist': 15, 'speeding': bool} or None
  eta: '15:07'   remain: metres to destination
  next: {'turn': ..., 'dist': ..., 'name': ...} or None  (None -> "목적지에 도착합니다")
"""
import math
import os
from PIL import Image, ImageDraw, ImageFont

from names import clean_name, fit_name

FONTS = os.environ.get('HUD_FONTS', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'fonts'))
TXT, NUM = os.path.join(FONTS, 'Pretendard-Bold.otf'), os.path.join(FONTS, 'Pretendard-ExtraBold.otf')
W, H, K = 248, 116, 4
WH, GR, RD, DK = (250, 250, 250), (110, 235, 40), (235, 35, 35), (15, 15, 15)
DIV_Y = 88


def F(p, s):
    return ImageFont.truetype(p, s, layout_engine=ImageFont.Layout.BASIC)


def fmt(m):
    return (f'{m}', 'm') if m < 1000 else (f'{m / 1000:.1f}', 'km')


def fit(text, maxw, sizes):
    return fit_name(text, maxw, lambda t, s: F(TXT, s).getlength(t), sizes)


# ---------- shapes (drawn at K x, then reduced) ----------
def rpath(pts, r):
    out = []
    for i, p in enumerate(pts):
        if 0 < i < len(pts) - 1:
            a, c = pts[i - 1], pts[i + 1]
            v1, v2 = (a[0] - p[0], a[1] - p[1]), (c[0] - p[0], c[1] - p[1])
            n1, n2 = math.hypot(*v1), math.hypot(*v2)
            s = (p[0] + v1[0] / n1 * r, p[1] + v1[1] / n1 * r)
            e = (p[0] + v2[0] / n2 * r, p[1] + v2[1] / n2 * r)
            for j in range(9):
                t = j / 8
                out.append(((1 - t) ** 2 * s[0] + 2 * (1 - t) * t * p[0] + t * t * e[0],
                            (1 - t) ** 2 * s[1] + 2 * (1 - t) * t * p[1] + t * t * e[1]))
        else:
            out.append(p)
    return out


def arrow(d, pts, w, head, hl, col):
    pts = [(x * K, y * K) for x, y in pts]
    w, head, hl = w * K, head * K, hl * K
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    L = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    tip, base = (x2, y2), (x2 - ux * hl, y2 - uy * hl)
    body = [p for p in pts[:-1] if math.hypot(p[0] - tip[0], p[1] - tip[1]) > hl + 1] + [base]
    lf, rt = [], []
    for i, p in enumerate(body):
        a, b = body[max(i - 1, 0)], body[min(i + 1, len(body) - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        n = math.hypot(tx, ty) or 1
        nx, ny = -ty / n, tx / n
        lf.append((p[0] + nx * w / 2, p[1] + ny * w / 2))
        rt.append((p[0] - nx * w / 2, p[1] - ny * w / 2))
    px, py = -uy, ux
    d.polygon(lf + [(base[0] + px * head, base[1] + py * head), tip,
                    (base[0] - px * head, base[1] - py * head)] + rt[::-1], fill=col)


def turn_path(kind, x, y, w, h):
    """a turn arrow in the box x, y, w, h (logical px): stem from the bottom middle."""
    cx = x + w * 0.42
    if kind == 'straight':
        return [(x + w / 2, y + h), (x + w / 2, y)]
    if kind == 'uturn':
        return rpath([(x + w * 0.75, y + h), (x + w * 0.75, y + h * 0.25), (x + w * 0.2, y + h * 0.25), (x + w * 0.2, y + h * 0.6)], w * 0.25)
    dx = 1 if kind == 'right' else -1
    cx = x + w * (0.3 if dx > 0 else 0.7)
    turn_y = y + h * 0.38
    return rpath([(cx, y + h), (cx, turn_y), (cx + dx * w * 0.68, turn_y)], w * 0.3)


def dest_mark(d, x, y, w, h, s=1.0):
    cx = x + w / 2
    arrow_stem = [(cx * K, (y + h) * K), (cx * K, (y + h * 0.42) * K)]
    d.line(arrow_stem, fill=WH, width=int(w * 0.24 * K))
    r = w * 0.34
    d.ellipse([(cx - r) * K, (y + h * 0.05) * K, (cx + r) * K, (y + h * 0.05 + 2 * r) * K], fill=WH)
    ri = r * 0.45
    cy = y + h * 0.05 + r
    d.ellipse([(cx - ri) * K, (cy - ri) * K, (cx + ri) * K, (cy + ri) * K], fill=(0, 0, 0))


RB_EXITS = [-135, -90, -45, 0, 45, 90, 135, 180]  # roundabout exits drawn (degrees from straight on, + right)


def uturn_arrow(d, x, y, w, h, small, col):
    """a wide U: up the right leg, over the top, down the left leg to a head pointing down (right-hand traffic)."""
    sw = w * (0.2 if small else 0.19)
    head, hl = w * (0.23 if small else 0.22), w * (0.26 if small else 0.24)
    xl, xr = x + head + 0.5, x + w - sw / 2 - 0.5
    r = (xr - xl) / 2
    top = y + sw / 2 + 1
    arrow(d, rpath([(xr, y + h), (xr, top), (xl, top), (xl, y + h * (0.62 if small else 0.6))], r), sw, head, hl, col)


RING_DIM = (95, 95, 95)


def ring_centre(angle, x, y, w, h, small):
    """the ring's centre in round_arrow's box (the exit number is written there: gen_assets RB_CENTRES)"""
    sw = w * (0.17 if small else 0.13)
    r = w * (0.22 if small else 0.28)
    entry = h * (0.16 if small else 0.13)
    room = w / 2 - r - sw - 0.5
    side = 0 if angle >= 180 else math.sin(math.radians(angle))
    return x + w / 2 - room * side, y + h - entry - r - sw * 0.5


def round_arrow(d, angle, x, y, w, h, small, col):
    """roundabout: a dim ring, a short entry from the bottom, the way round counter-clockwise (seen from above: bottom,
    right, top, left) drawn bright, and a long exit leaving the ring outward at the exit angle, as long as the box allows
    (2026-12-15: the entry was most of the height and the exit so short that its head sat on the ring)."""
    sw = w * (0.17 if small else 0.13)
    r = w * (0.22 if small else 0.28)  # big: room for the exit number inside
    entry = h * (0.16 if small else 0.13)  # the stem below the ring
    # a sideways exit: the ring (and its entry) moves to the other side, so the exit gets the room
    cx, cy = ring_centre(angle, x, y, w, h, small)
    rw = max(1.0, sw * 0.4)
    d.ellipse([(cx - r - rw / 2) * K, (cy - r - rw / 2) * K, (cx + r + rw / 2) * K, (cy + r + rw / 2) * K], fill=RING_DIM)
    ri = r - rw / 2
    d.ellipse([(cx - ri) * K, (cy - ri) * K, (cx + ri) * K, (cy + ri) * K], fill=(0, 0, 0))
    a_end = -90 if angle >= 180 else angle
    pts = [(cx, y + h), (cx, cy + r + sw * 0.5)]
    steps = 30
    for i in range(1, steps + 1):
        phi = math.radians(180 + (a_end - 180) * i / steps)
        pts.append((cx + r * math.sin(phi), cy - r * math.cos(phi)))
    head, hl = w * (0.2 if small else 0.16), w * (0.22 if small else 0.19)
    if angle >= 180:  # all the way round and back down, left of the entry
        pts.append((cx - r, y + h - 0.5))  # the tip at the bottom edge
        head *= 0.8
    else:
        phi = math.radians(a_end)
        ux, uy = math.sin(phi), -math.cos(phi)
        ox, oy = cx + r * ux, cy + r * uy  # where the exit leaves the ring
        m = head * 0.55  # the head's corners stay inside the box
        fit = []
        if ux > 1e-6:
            fit.append((x + w - 0.5 - ox) / ux)
        if ux < -1e-6:
            fit.append((x + 0.5 - ox) / ux)
        if uy < -1e-6:
            fit.append((y + 0.5 - oy) / uy)
        if uy > 1e-6:
            fit.append((y + h - 0.5 - oy) / uy)
        arm = min([w * (0.6 if small else 0.5)] + fit)
        if abs(ux) > 0.2 and abs(uy) > 0.2:
            arm -= m * 0.6  # diagonal: a corner of the head points at the edge
        pts.append((ox + arm * ux, oy + arm * uy))
    arrow(d, pts, sw, head, hl, col)


GREY_ROAD = (120, 120, 120)


def exit_paths(side, x, y, w, h):
    """an exit (off-ramp): one white stem from the bottom up to the fork, then the white exit to one side; the grey main road
    goes on straight from the fork only (nothing grey below it). side +1 right, -1 left. Returns (road, exit centre lines)."""
    cx = x + w * (0.3 if side > 0 else 0.7)
    fork = y + h * 0.62
    road = [(cx, fork), (cx, y + h * 0.02)]
    ex = rpath([(cx, y + h), (cx, fork), (cx + side * w * 0.52, y + h * 0.16)], w * 0.34)
    return road, ex


def draw_exit(d, side, x, y, w, h, small, col, road_col, part='both'):
    """the grey road first, the white exit over it"""
    road, ex = exit_paths(side, x, y, w, h)
    if part in ('both', 'road'):
        arrow(d, road, w * (0.2 if small else 0.18), w * (0.26 if small else 0.22), w * (0.28 if small else 0.24), road_col)
    if part in ('both', 'arrow'):
        if small:
            arrow(d, ex, w * 0.26, w * 0.32, w * 0.34, col)
        else:
            arrow(d, ex, w * 0.22, w * 0.29, w * 0.31, col)


def draw_turn(d, kind, x, y, w, h, small, col=None):
    col = col or WH
    if kind == 'arrive':
        return dest_mark(d, x, y, w, h)
    if kind == 'uturn':
        return uturn_arrow(d, x, y, w, h, small, col)
    if kind.startswith('rb'):
        return round_arrow(d, int(kind[2:]), x, y, w, h, small, col)
    if kind.startswith('exit'):  # exit_left / exit_right: grey road + white exit; exitroad_* / exitarrow_*: one part (the masks)
        side = 1 if kind.endswith('right') else -1
        part = 'road' if kind.startswith('exitroad') else 'arrow' if kind.startswith('exitarrow') else 'both'
        return draw_exit(d, side, x, y, w, h, small, col, col if part == 'road' else GREY_ROAD, part)
    if small:
        arrow(d, turn_path(kind, x, y, w, h), w * 0.28, w * 0.34, w * 0.36, col)
    else:
        arrow(d, turn_path(kind, x, y, w, h), w * 0.24, w * 0.3, w * 0.32, col)


def big_arrow(d, kind, box):
    draw_turn(d, kind, *box, False)


def small_arrow(d, kind, box):
    draw_turn(d, kind, *box, True)


LANE_ARM_Y = 17     # where a left/right arm leaves the stem (from the top of the lane row)


def lane_paths(dirs, cx, lw, y0, y1):
    """centre lines of the arrows of one lane, top to bottom: straight on top, left/right arms leaving the stem at a
    right angle below it, a U-turn hook lowest (left off the stem, bending down). A lone U-turn is a whole U.
    Returns [(points, stroke, head half-width, head length)]."""
    out = []
    u = 'uturn' in dirs
    alone = len(dirs) == 1
    reach = max(5.0, min(lw * (0.62 if alone else 0.46), 17.0 if alone else 15.0))
    has_s = 'straight' in dirs
    has_arm = 'left' in dirs or 'right' in dirs
    # tiers from the top: straight's tip; the arms (on top, level with a straight tip, when there is no straight); the U hook
    arm_y = y0 + (5 if not has_s else 13 if u else LANE_ARM_Y)
    hook_y = y0 + (25 if has_s and has_arm else 17)
    for dr in dirs:
        if dr == 'straight':
            out.append(([(cx, y1), (cx, y0)], 4, 4.5, 6))
        elif dr in ('left', 'right'):
            s = 1 if dr == 'right' else -1
            sx = cx - s * reach * 0.4 if alone else cx  # a lone turn: stem shifted away so the arm has room
            out.append((rpath([(sx, y1), (sx, arm_y), (sx + s * reach, arm_y)], 4.5), 4, 5, 6))
        elif dr == 'uturn' and alone:
            span = max(6.0, min(lw * 0.36, 11.0))
            sx = cx + span / 2
            top = y0 + 3
            out.append((rpath([(sx, y1), (sx, top), (sx - span, top), (sx - span, y0 + 19)], span / 2), 3.6, 4.2, 5))
        elif dr == 'uturn':  # under the other arrows: a hook off the stem to the left, pointing back down
            span = max(5.0, min(lw * 0.3, 8.0))
            hy = hook_y
            out.append((rpath([(cx, y1), (cx, hy), (cx - span, hy), (cx - span, min(y1 - 1, hy + 13))], span / 2), 3.4, 3.8, 4.5))
    return out


def lanes_draw(d, lanes, x0, x1, y0, y1):
    n = len(lanes)
    lw = (x1 - x0) / n
    for i, ln in enumerate(lanes):
        cx = x0 + lw * (i + 0.5)
        col = GR if ln['rec'] else WH
        for pts, w, head, hl in lane_paths(ln['dirs'], cx, lw, y0, y1):
            arrow(d, pts, w, head, hl, col)
        if i < n - 1:
            xs = x0 + lw * (i + 1)
            for yy in range(int(y0), int(y1), 6):
                d.line([(xs * K, yy * K), (xs * K, (yy + 3) * K)], fill=WH, width=K)


def section_block(d, tx, sec, x, y):
    over = sec['avg'] > sec['limit']
    camera_sign(d, x + 13, y + 13, 13, over)
    tx.add((x + 13, y + 18), str(sec['limit']), NUM, 11, WH if over else DK, anchor='ms')
    tx.add((x + 32, y + 9), '구간 평균', TXT, 9)
    tx.add((x + 32, y + 26), str(sec['avg']), NUM, 17, RD if over else WH, hard=True)
    ax = x + 32 + F(NUM, 17).getlength(str(sec['avg'])) + 2
    tx.add((ax, y + 26), 'km/h', TXT, 9, RD if over else WH)
    # remaining: bar shrinking toward the end of the section
    bx0, bx1, by = x, x + 96, y + 34
    frac = max(0.0, min(1.0, sec['remain'] / sec['length']))
    d.rectangle([bx0 * K, by * K, bx1 * K, (by + 4) * K], fill=(70, 70, 70))
    d.rectangle([bx0 * K, by * K, (bx0 + (bx1 - bx0) * frac) * K, (by + 4) * K], fill=RD if over else WH)
    v, u = fmt(sec['remain'])
    tx.add((bx1, y + 49), '남은 ' + v + u, TXT, 10, anchor='rs')


def camera_sign(d, cx, cy, r, speeding):
    d.ellipse([(cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K], fill=RD)
    if not speeding:
        ri = r - 3.5
        d.ellipse([(cx - ri) * K, (cy - ri) * K, (cx + ri) * K, (cy + ri) * K], fill=WH)


# ---------- text (drawn at 1 x, hinted, edges sharpened) ----------
class Text:
    def __init__(self):
        self.items = []  # (xy, text, font, size, colour, anchor, hard)

    def add(self, xy, t, font, size, col=WH, anchor='ls', hard=False):
        self.items.append((xy, t, font, size, col, anchor, hard))

    def num(self, x, y, value_m, size, unit_size, col=WH):
        """distance with its unit right after it; returns the end x."""
        v, u = fmt(value_m)
        self.add((x, y), v, NUM, size, col, hard=True)
        x2 = x + F(NUM, size).getlength(v) + 1.5
        self.add((x2, y), u, TXT, unit_size, col)
        return x2 + F(TXT, unit_size).getlength(u)

    def paint(self, img):
        for xy, t, font, size, col, anchor, hard in self.items:
            m = Image.new('L', (W, H))
            ImageDraw.Draw(m).text(xy, t, font=F(font, size), fill=255, anchor=anchor)
            lo, hi = (80, 150) if hard else (60, 170)
            m = m.point(lambda v: 0 if v < lo else 255 if v > hi else int((v - lo) * 255 / (hi - lo)))
            img = Image.composite(Image.new('RGB', (W, H), col), img, m)
        return img


def render(st):
    big = Image.new('RGB', (W * K, H * K))
    d = ImageDraw.Draw(big)
    tx = Text()
    lanes, cam = st.get('lanes'), st.get('camera')
    RIGHT_X = 158  # right column starts here

    # --- upper zone ---
    sec = st.get('section')
    if cam or sec:
        big_arrow(d, st['turn'], (4, 4, 44, 52))
        end = tx.num(4, 82, st['dist'], 24, 14)
        if cam:
            cx = 72
            camera_sign(d, cx, 22, 13, cam['speeding'])
            tx.add((cx, 27), str(cam['limit']), NUM, 11, WH if cam['speeding'] else DK, anchor='ms')
            tx.num(cx + 18, 29, cam['dist'], 15, 12, RD if cam['speeding'] else WH)
        else:
            section_block(d, tx, sec, 58, 6)
        name_x, name_y = end + 6, 81
        name_w = (246 if lanes else RIGHT_X - 4) - name_x
    else:
        big_arrow(d, st['turn'], (4, 8, 46, 72))
        tx.num(60, 40, st['dist'], 26, 15)
        if lanes:
            name_x, name_y, name_w = 60, 78, 246 - 60
        else:
            name_x, name_y, name_w = 60, 72, RIGHT_X - 4 - 60
    t, s = fit(clean_name(st.get('name'), st['turn']), name_w, [18, 17, 16, 15, 14, 13, 12])
    tx.add((name_x, name_y), t, TXT, s)

    if lanes:
        lanes_draw(d, lanes, RIGHT_X, 246, 8, 46)
    else:  # arrival time and remaining distance
        cx = (RIGHT_X + 246) / 2
        tx.add((cx, 18), '도착시간', TXT, 12, anchor='ms')
        tx.add((cx, 34), st['eta'], NUM, 14, anchor='ms', hard=True)
        tx.add((cx, 52), '남은거리', TXT, 12, anchor='ms')
        v, u = fmt(st['remain'])
        wv, wu = F(NUM, 14).getlength(v), F(TXT, 10).getlength(u)
        x0 = cx - (wv + 1.5 + wu) / 2
        tx.num(x0, 68, st['remain'], 14, 10)

    d.line([(0, DIV_Y * K), (247 * K, DIV_Y * K)], fill=WH, width=2 * K)

    # --- lower zone ---
    nx = st.get('next')
    if nx:
        small_arrow(d, nx['turn'], (6, 92, 18, 22))
        end = tx.num(32, 111, nx['dist'], 14, 10)
        t, s = fit(clean_name(nx.get('name'), nx['turn']), 246 - (end + 7), [18, 17, 16, 15, 14, 13])
        tx.add((end + 7, 111), t, TXT, s)
    else:
        small_arrow(d, 'arrive', (6, 92, 18, 22))
        tx.add((32, 111), '목적지에 도착합니다', TXT, 16)

    img = big.resize((W, H), Image.LANCZOS)
    return tx.paint(img)
