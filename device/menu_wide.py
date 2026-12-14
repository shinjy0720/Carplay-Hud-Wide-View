#!/usr/bin/env python3
"""Wide View's own car menu (CarPlay Advanced Settings > HUD effects), patched into the plugin source by hud_wide.py.

Kept:   Arrival time and distance, Lane guidance, Street and drive time (no route), Song title on change,
        Yield to the car's camera warning, Speed cameras, HUD debug log (all read again by the HUD within 5 s).
Out:    Turn arrow, Effect colour >, Compass (no route), Picture without a route >, Below without a route >,
        Reduce latency (always on), Scroll long text, Lanes or next turn below the arrow, Distance bar, Orange turn arrow when speeding
        (the Wide View picture replaces what they changed).
Changed: Blink near the turn: the green blink of the Wide View arrow within 50 m (file hud_blink_off, on by default).
New:    Middle without a route > Song now (always) / Song now (on a change) / Nothing / 3-door (F56) / 5-door (F55) / Convertible (F57) / Clubman (F54) / Countryman (F60)
        (file wideview_car), Album art (file hud_art_off, present = off).
Ids 400..473 and texts 60..70 are unused by the plugin (its highest: id 329, text 57)."""
import os
import re

# the middle without a route, in menu order: the song (always / on a change), nothing, or a car (file wideview_car; 'off' = no file)
CARS = [('off', 'Song now (always)'), ('chg', 'Song now (on a change)'), ('nil', 'Nothing'), ('f56', '3-door (F56)'),
        ('f55', '5-door (F55)'), ('f57', 'Convertible (F57)'), ('f54', 'Clubman (F54)'), ('f60', 'Countryman (F60)')]
DROP = ['84', '234', '250', '254', '270', '274', '322', '92', '290', '310']  # actions of the rows taken out
ACT_SUB, STATE_SUB, ACT_CAR0, MOD_CAR0, TXM_CAR0, TXT_CAR0 = 400, 401, 402, 408, 414, 60
TXM_SUB, BTN_SUB, CMP_CAR0 = 420, 421, 422
ACT_ART, MOD_ART, TXM_ART, CMP_ART, TXT_SUB, TXT_ART = 430, 431, 432, 433, 66, 67
ACT_MOV, MOD_MOV, TXM_MOV, CMP_MOV, TXT_MOV = 434, 435, 436, 437, 68


def ids(i):  # (action, model, text model, component, text) of row i: the first six kept their beta.2 ids, the rest from 440 / text 69
    if i < 6:
        return ACT_CAR0 + i, MOD_CAR0 + i, TXM_CAR0 + i, CMP_CAR0 + i, TXT_CAR0 + i
    j = i - 6
    return 440 + j, 450 + j, 460 + j, 470 + j, 69 + j


def once(s, a, b, tag):
    n = s.count(a)
    if n != 1:
        raise SystemExit('[menu_wide] %s: anchor found %d times: %r' % (tag, n, a[:70]))
    return s.replace(a, b)


def xml(s, path):
    tag = os.path.basename(path)
    m = re.search(r'(<hmiState id="81"[^>]*>\s*<components>)(.*?)(</components>\s*</hmiState>)', s, re.S)
    if not m:
        raise SystemExit('[menu_wide] %s: HUD effects state not found' % tag)
    rows = m.group(2)
    ind = re.search(r'\n([ \t]*)<', rows).group(1)
    for a in DROP:
        rows, n = re.subn(r'\n[ \t]*<(?:checkbox|button) action="%s" [^>]*/>' % a, '', rows)
        if n != 1:
            raise SystemExit('[menu_wide] %s: row %s found %d times' % (tag, a, n))
    rows, n = re.subn(r'(\n[ \t]*<checkbox action="230" [^>]*/>)',
                      r'\1\n%s<button action="%d" id="%d" model="%d" text=""/>\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>'
                      % (ind, ACT_SUB, BTN_SUB, TXM_SUB, ind, ACT_MOV, CMP_MOV, MOD_MOV, TXM_MOV), rows)
    rows, k = re.subn(r'(\n[ \t]*<checkbox action="238" [^>]*/>)',
                      r'\1\n%s<checkbox action="%d" id="%d" model="%d" text="" textModel="%d"/>' % (ind, ACT_ART, CMP_ART, MOD_ART, TXM_ART), rows)
    if n != 1 or k != 1:
        raise SystemExit('[menu_wide] %s: rows 230 / 238 not found' % tag)
    radios = ''.join('%s  <radiobutton action="%d" id="%d" model="%d" text="" textModel="%d"/>\n' % (
        ind[:-2] if len(ind) >= 2 else ind, ids(i)[0], ids(i)[3], ids(i)[1], ids(i)[2]) for i in range(len(CARS)))
    so = ind[:-4] if len(ind) >= 4 else ''
    state = '\n%s<hmiState id="%d" text="Middle without a route" textModel="%d">\n%s  <components>\n%s%s  </components>\n%s</hmiState>' % (
        so, STATE_SUB, TXM_SUB, so, radios.replace(ind[:-2] + '  <radio', so + '    <radio'), so, so)
    s = s[:m.start()] + m.group(1) + rows + m.group(3) + state + s[m.end():]
    acts = '<hmiAction id="%d" target="%d"/>' % (ACT_SUB, STATE_SUB) + ''.join('<raAction id="%d"/>' % ids(i)[0] for i in range(len(CARS))) \
        + '<raAction id="%d"/><raAction id="%d"/>' % (ACT_ART, ACT_MOV)
    k = s.rfind('</actions>')
    s = s[:k] + acts + '\n  ' + s[k:]
    mods = '<textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (TXM_SUB, TXT_SUB)
    for i in range(len(CARS)):
        mods += '<raBoolModel id="%d"/><textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (ids(i)[1], ids(i)[2], ids(i)[4])
    mods += '<raBoolModel id="%d"/><textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (MOD_ART, TXM_ART, TXT_ART)
    mods += '<raBoolModel id="%d"/><textIdModel id="%d" textId="%d"><synonyms/></textIdModel>' % (MOD_MOV, TXM_MOV, TXT_MOV)
    s = once(s, '</models>', mods + '\n  </models>', tag)
    return s


CPM_CODE = r'''
// Wide View (menu_wide.py): "HUD effects > Car picture (no route)" (file wideview_car: f56 f55 f57 f54 f60, none without the file)
// and "HUD effects > Album art" (file hud_art_off, present = off). The HUD reads both again within 5 s.
namespace widemenu {
const unsigned kCarActs[] = { %(ACTS)s }, kCarModels[] = { %(MODS)s };
const unsigned kArtAct = %(ACT_ART)d, kArtModel = %(MOD_ART)d;
const unsigned kMovAct = %(ACT_MOV)d, kMovModel = %(MOD_MOV)d;
const int kN = %(N)d;
const char *const kWords[kN] = { %(WORDS)s };
const char *const kLabels[kN] = { %(LABELS)s };
const char *const kCarFile = "/var/opt/hmi/data/rw/carplaymenu/wideview_car";
const char *const kArtFile = "/var/opt/hmi/data/rw/carplaymenu/hud_art_off";
const char *const kMovFile = "/var/opt/hmi/data/rw/carplaymenu/hud_car_move_off";
int carLevelW() {
  int fd = open(kCarFile, 0);
  if (fd < 0)
    return 0;
  char b[8] = { 0 };
  long n = read(fd, b, sizeof b - 1);
  close(fd);
  for (int k = 1; k < kN; k++)
    if (n >= 3 && b[0] == kWords[k][0] && b[1] == kWords[k][1] && b[2] == kWords[k][2])
      return k;
  return 0;
}
bool offFileOn(const char *f) {  // on = the off file absent
  int fd = open(f, 0);
  if (fd < 0)
    return true;
  close(fd);
  return false;
}
bool toggleOff(const char *f, unsigned model, const char *label) {
  bool on = !offFileOn(f);
  mkdir(kCfgDir, 0777);
  if (on)
    unlink(f);
  else {
    int fd = open(f, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, "1", 1);
      (void)w;
      close(fd);
    }
  }
  g_app->updateModel(model, on);
  char b[120];
  snprintf(b, sizeof b, "CarPlayMenu: %%s -> %%s (applies within 5 s)", label, on ? "ON" : "OFF");
  logLine(b);
  return true;
}
bool onMove(void *, const bmw::Parcel &) {
  return toggleOff(kMovFile, kMovModel, "Move the car (no route)");
}
bool artOn() {
  return offFileOn(kArtFile);
}
bool setCarW(int k) {
  mkdir(kCfgDir, 0777);
  if (k == 0)
    unlink(kCarFile);
  else {
    int fd = open(kCarFile, O_WRONLY | O_CREAT | O_TRUNC, 0666);
    if (fd >= 0) {
      long w = write(fd, kWords[k], 3);
      (void)w;
      close(fd);
    }
  }
  for (int j = 0; j < kN; j++)
    g_app->updateModel(kCarModels[j], j == k);
  char b[120];
  snprintf(b, sizeof b, "CarPlayMenu: Middle without a route -> %%s (applies within 5 s)", kLabels[k]);
  logLine(b);
  return true;
}
bool onArt(void *, const bmw::Parcel &) {
  return toggleOff(kArtFile, kArtModel, "Album art");
}
%(STUBS)s
}  // namespace widemenu
'''


def cpm(s, path):
    stubs = ''.join('bool onCar%d(void *, const bmw::Parcel &) {\n  return setCarW(%d);\n}\n' % (i, i) for i in range(len(CARS)))
    code = CPM_CODE % dict(ACTS=', '.join(str(ids(i)[0]) for i in range(len(CARS))), MODS=', '.join(str(ids(i)[1]) for i in range(len(CARS))), ACT_ART=ACT_ART, MOD_ART=MOD_ART, ACT_MOV=ACT_MOV, MOD_MOV=MOD_MOV, N=len(CARS),
                           WORDS=', '.join('"%s"' % w for w, _ in CARS), LABELS=', '.join('"%s"' % l for _, l in CARS), STUBS=stubs)
    s = once(s, 'bool appOnInit(bmw::PluginApp *self) {', code + '\nbool appOnInit(bmw::PluginApp *self) {', 'cpm.cpp')
    reg = '''  {  // Wide View (menu_wide.py)
    static const Stub wcars[widemenu::kN] = { %s };
    for (int k = 0; k < widemenu::kN; k++) {
      bmw::ActionDelegate d;
      d.object = self;
      d.stub = wcars[k];
      self->addHandler(widemenu::kCarActs[k], d);
    }
    bmw::ActionDelegate d;
    d.object = self;
    d.stub = widemenu::onArt;
    self->addHandler(widemenu::kArtAct, d);
    d.stub = widemenu::onMove;
    self->addHandler(widemenu::kMovAct, d);
  }
  static const Stub cols[3] = { onColOrange, onColGrey, onColWhite };''' % ', '.join('widemenu::onCar%d' % i for i in range(len(CARS)))
    s = once(s, '  static const Stub cols[3] = { onColOrange, onColGrey, onColWhite };', reg, 'cpm.cpp')
    s = once(s, '  int cl = colourLevel();', '''  {  // Wide View (menu_wide.py)
    int wc = widemenu::carLevelW();
    for (int k = 0; k < widemenu::kN; k++)
      self->updateModel(widemenu::kCarModels[k], k == wc);
    self->updateModel(widemenu::kArtModel, widemenu::artOn());
    self->updateModel(widemenu::kMovModel, widemenu::offFileOn(widemenu::kMovFile));
  }
  int cl = colourLevel();''', 'cpm.cpp')
    s = once(s, '  { "hud_blink", 88, 89, "Blink near the turn", false },',
             '  { "hud_blink_off", 88, 89, "Blink near the turn", true, true, true },  // Wide View: the green blink, on by default, live',
             'cpm.cpp')
    s = once(s, 'kHudOnly ? "applies at the next CarPlay connection, or Restart to apply" : "applies after Restart to apply"',
             '"applies within 5 s (Wide View)"', 'cpm.cpp')
    return s


def texts(s, path):
    add = ''.join("    %d: '%s',\n" % (ids(i)[4], l) for i, (_, l) in enumerate(CARS))
    add += "    %d: 'Middle without a route',\n    %d: 'Album art',\n    %d: 'Move the car (no route)',\n" % (TXT_SUB, TXT_ART, TXT_MOV)
    s = once(s, "TEXTS = {\n", "TEXTS = {\n" + add, 'texts.py')
    return s


def patched(root):
    """path -> new text for the menu (nothing written here: hud_wide.py writes once everything is checked)"""
    out = {}
    p = os.path.join(root, 'plugin', 'CarPlayMenu.xml')  # build.sh cuts the HUD-only menu out of it
    out[p] = xml(open(p, encoding='utf-8').read(), p)
    b = os.path.join(root, 'build.sh')
    out[b] = once(open(b, encoding='utf-8').read(), 'keep_states = {20, 81, 93, 291, 311, 121, 41, 44, 50}',
                  'keep_states = {20, 81, 93, 291, 311, 121, 41, 44, 50, %d}' % STATE_SUB, 'build.sh')
    for f, fn in (('cpm.cpp', cpm), ('texts.py', texts)):
        p = os.path.join(root, 'src', f)
        out[p] = fn(open(p, encoding='utf-8').read(), p)
    return out
