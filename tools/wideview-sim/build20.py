#!/usr/bin/env python3
"""Builds the Wide View 0.2 simulator: v2/rgwide.cpp (the 2.0 glue in librghook-chs.so, unchanged) + device/wideview.h -> WebAssembly
-> one HTML page (template20.html).

    python3 tools/wideview-sim/build20.py [out.html]

Needs clang with the wasm32 target and wasm-ld, fonts/ for gen_assets, and two headers of the pinned 2.0 sources: src/rgview.h of
st1ng/nbtevo-carplay-advanced and include/clusterhud.h of st1ng/clusterhud-service ($UPSTREAM_SRC / $CLUSTERHUD_SRC git checkouts,
else fresh clones of the tags v2/build20.py pins).
"""
import base64
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
sys.path.insert(0, os.path.join(ROOT, 'v2'))
import build20  # noqa: E402  (the pinned upstream tags and the checkout helper)

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'wideview-sim-2.0.html')
subprocess.run([sys.executable, os.path.join(ROOT, 'device', 'gen_assets.py')], check=True)
tmp = tempfile.mkdtemp(prefix='wv20sim-')
up, chs = os.path.join(tmp, 'up'), os.path.join(tmp, 'chs')
build20.checkout('UPSTREAM_SRC', build20.UPSTREAM[0], build20.UPSTREAM[1], up)
build20.checkout('CLUSTERHUD_SRC', build20.CLUSTERHUD[0], build20.CLUSTERHUD[1], chs)
src = os.path.join(tmp, 'src')
os.makedirs(src)
for f in (os.path.join(ROOT, 'v2', 'rgwide.cpp'), os.path.join(ROOT, 'v2', 'rgwide.h'), os.path.join(HERE, 'sim20', 'rgadas.h'),
          os.path.join(up, 'src', 'rgview.h'), os.path.join(chs, 'include', 'clusterhud.h'), os.path.join(HERE, 'wv20_wasm.cpp'),
          os.path.join(ROOT, 'device', 'wideview.h'), os.path.join(ROOT, 'device', 'wideview_assets.h'),
          os.path.join(ROOT, 'device', 'wvcars.h')):
    shutil.copy(f, src)
wasm = os.path.join(tmp, 'wv20.wasm')
subprocess.run(['clang++', '--target=wasm32', '-O2', '-std=c++14', '-nostdlib', '-ffreestanding', '-fno-exceptions', '-fno-rtti',
                '-fno-builtin', '-w', '-DRGHOOK_CHS', '-DWV_SIM', '-I' + src, '-Wl,--no-entry', '-Wl,--export-memory', '-Wl,-z,stack-size=262144',
                '-o', wasm, os.path.join(src, 'wv20_wasm.cpp')], check=True)
b64 = base64.b64encode(open(wasm, 'rb').read()).decode()
page = open(os.path.join(HERE, 'template20.html'), encoding='utf-8').read().replace('__WASM_B64__', b64)
import json  # noqa: E402  (beta.19: the paints of each model for the page's colour list)
paints = json.load(open(os.path.join(ROOT, 'device', 'art', 'cars_color', 'colors.json'), encoding='utf-8'))
page = page.replace('__PAINTS_JSON__', json.dumps({m: [[p['ko'], p['code'], p['rgb']] for p in v['paints']] for m, v in paints.items()},
                                                  ensure_ascii=False))
# 1.0.1: the car menu's tree (v2/menu20.py ROWS / GROUPS), so the page's card is the car's: [file, Korean, place] / [key, parent, Korean]
import menu20  # noqa: E402
page = page.replace('__MENU_JSON__', json.dumps({'rows': [[r[0], r[2], r[3]] for r in menu20.ROWS],
                                                 'groups': [[g[0], g[1], g[8]] for g in menu20.GROUPS]}, ensure_ascii=False))
# 1.0.1: SIM_PLATFORM=aa builds the Android Auto page (AA_HUD_WIDE_VIEW: same drawing code, AA's turn list, no next-turn distance,
# arrival as "HH:MM" text); SIM_CP_URL / SIM_AA_URL: the two pages' links for the switch at the top
page = (page.replace('__PLATFORM__', os.environ.get('SIM_PLATFORM', 'cp'))
        .replace('__CP_URL__', os.environ.get('SIM_CP_URL', '')).replace('__AA_URL__', os.environ.get('SIM_AA_URL', '')))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
open(out, 'w', encoding='utf-8').write(page)
print('%s: %d KB (wasm %d KB)' % (os.path.relpath(out), len(page) // 1024, os.path.getsize(wasm) // 1024))
