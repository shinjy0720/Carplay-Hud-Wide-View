#!/usr/bin/env python3
"""Builds the Wide View simulator: device/wideview.h (the head unit's renderer, unchanged) -> WebAssembly -> one HTML page.

    python3 tools/wideview-sim/build.py [out.html]     (clang with the wasm32 target, wasm-ld; fonts/ for gen_assets)
"""
import base64
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..')
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'wideview-sim.html')
subprocess.run([sys.executable, os.path.join(ROOT, 'device', 'gen_assets.py')], check=True)
wasm = os.path.join(tempfile.mkdtemp(), 'wv.wasm')
subprocess.run(['clang++', '--target=wasm32', '-O2', '-std=c++11', '-nostdlib', '-ffreestanding', '-fno-exceptions', '-fno-rtti',
                '-fno-builtin', '-w', '-I' + os.path.join(ROOT, 'device'), '-Wl,--no-entry', '-Wl,--export-memory',
                '-Wl,-z,stack-size=262144', '-o', wasm, os.path.join(HERE, 'wv_wasm.cpp')], check=True)
b64 = base64.b64encode(open(wasm, 'rb').read()).decode()
page = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read().replace('__WASM_B64__', b64)
os.makedirs(os.path.dirname(out), exist_ok=True)
open(out, 'w', encoding='utf-8').write(page)
print('%s: %d KB (wasm %d KB)' % (os.path.relpath(out), len(page) // 1024, os.path.getsize(wasm) // 1024))
