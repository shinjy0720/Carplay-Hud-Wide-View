#!/usr/bin/env python3
"""Wide View 0.2 payload: st1ng/nbtevo-carplay-advanced 2.0 (pinned below) + v2/patch20.py, built with its own build.sh, packed in
the installer app's format (carplay/ + mini-hud-payload-V<version>.zip + SHA256SUMS.txt).

    python3 v2/build20.py <out dir> <version> [cameras.bin]

Sources: $UPSTREAM_SRC / $CLUSTERHUD_SRC (git checkouts) or fresh clones of the pinned tags. The clusterhud service itself is not
rebuilt: 2.0's own prebuilt plugin/libclusterhud-svc.so (with its clusterhud.version) goes in, as upstream ships it; only the client
library is compiled from the clusterhud checkout (the commit that version names).
"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..')
UPSTREAM = ('https://github.com/st1ng/nbtevo-carplay-advanced', 'v2.0.0-beta.16')
CLUSTERHUD = ('https://github.com/st1ng/clusterhud-service', 'f61d2b5')  # 0.5.17 (MINI F5x HUD pictures whole, at most 65,535 bytes); 2.0.0-beta.16


def run(cmd, **kw):
    print('+', ' '.join(cmd) if isinstance(cmd, list) else cmd, flush=True)
    subprocess.run(cmd, check=True, **kw)


def checkout(env, url, ref, dest):
    src = os.environ.get(env)
    if src:
        run(['git', '-C', src, 'fetch', '-q', '--depth', '200', 'origin', 'tag', ref] if ref.startswith('v') else ['true'])
        os.makedirs(dest, exist_ok=True)
        arch = subprocess.run(['git', '-C', src, 'archive', ref], check=True, capture_output=True).stdout
        subprocess.run(['tar', '-x', '-C', dest], input=arch, check=True)
        return
    run(['git', 'clone', '-q', '--depth', '200', url, dest])
    if ref.startswith('v'):
        run(['git', '-C', dest, 'fetch', '-q', '--depth', '1', 'origin', 'tag', ref])
    run(['git', '-C', dest, 'checkout', '-q', ref])


def main():
    out, version = os.path.abspath(sys.argv[1]), sys.argv[2]
    cams = sys.argv[3] if len(sys.argv) > 3 else ''
    work = os.path.join(out, 'work20')
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    up, chs = os.path.join(work, 'nbtevo-carplay-advanced'), os.path.join(work, 'clusterhud')
    run([sys.executable, os.path.join(ROOT, 'device', 'gen_assets.py')])
    checkout('UPSTREAM_SRC', UPSTREAM[0], UPSTREAM[1], up)
    checkout('CLUSTERHUD_SRC', CLUSTERHUD[0], CLUSTERHUD[1], chs)
    os.makedirs(os.path.join(chs, 'plugin'), exist_ok=True)
    for f in ('libclusterhud-svc.so', 'clusterhud.version'):  # the service as 2.0 ships it
        shutil.copy(os.path.join(up, 'plugin', f), os.path.join(chs, 'plugin', f))
    run([sys.executable, os.path.join(HERE, 'patch20.py'), up])
    os.makedirs(os.path.join(up, 'out', 'h264'), exist_ok=True)
    open(os.path.join(up, 'out', 'h264', 'keep.o'), 'w').close()  # build.sh's zsh glob wants one
    env = dict(os.environ, LLVM_ANY='1', CLUSTERHUD_SRC=chs)
    run(['zsh', './build.sh'], cwd=up, env=env)
    # 1.0.13 (test): the clusterhud service from its pinned source with v2/chs_swap.py (the MINI HUD's swap), in place of 2.0's prebuilt
    svc = os.path.join(work, 'clusterhud-svc')
    shutil.copytree(chs, svc)
    shutil.rmtree(os.path.join(svc, 'out'), ignore_errors=True)
    run([sys.executable, os.path.join(HERE, 'chs_swap.py'), svc])
    run(['bash', './build.sh'], cwd=svc, env=dict(os.environ, LLVM_ANY='1'))
    for f in ('libclusterhud-svc.so', 'clusterhud.version'):
        shutil.copy(os.path.join(svc, 'plugin', f), os.path.join(up, 'plugin', f))
    # the payload, as the installer app takes it
    pay = os.path.join(out, 'carplay')
    shutil.rmtree(pay, ignore_errors=True)
    os.makedirs(pay)
    shutil.copy(os.path.join(up, 'carplay-advanced.sh'), pay)
    for f in sorted(os.listdir(os.path.join(up, 'plugin'))):
        p = os.path.join(up, 'plugin', f)
        if os.path.isfile(p):
            shutil.copy(p, pay)
    for f in ('LICENSE', 'NOTICE'):
        if os.path.isfile(os.path.join(up, f)):
            shutil.copy(os.path.join(up, f), pay)
    if cams and os.path.isfile(cams):
        shutil.copy(cams, os.path.join(pay, 'cameras.bin'))
    with open(os.path.join(pay, 'VERSION.txt'), 'w') as f:
        f.write('V%s\n' % version)
    need = ('carplay-advanced.sh librghook.so librghook-kombi.so librghook-chs.so libcppinch.so libcppip.so libcpreboot.so libcpprobe.so '
            'boot.sh restart.sh wifi_ssh.sh libclusterhud-svc.so clusterhud.version CarPlayMenu.manifest CarPlayMenu.xml '
            'CarPlayMenu_ALL_Texts.zip CarPlayMenu_ALL_Images.zip libCarPlayMenu.so').split()
    missing = [f for f in need if not os.path.isfile(os.path.join(pay, f))]
    if missing:
        raise SystemExit('payload: missing %s' % ' '.join(missing))
    # 0.2.0-beta.38 (beta.37 shipped libCarPlayMenu.so with __aeabi_uidivmod undefined: a % by a variable): QNX's libc.so.3 has no
    # EABI helpers, so a library that leaves one undefined does not load on the unit (the AA copy's build stopped on it)
    nm = shutil.which('llvm-nm') or next((shutil.which('llvm-nm-%d' % v) for v in range(25, 13, -1) if shutil.which('llvm-nm-%d' % v)), None)
    if not nm:
        raise SystemExit('payload: no llvm-nm for the EABI check')
    for f in sorted(os.listdir(pay)):
        if f.endswith('.so'):
            und = subprocess.run([nm, '-u', os.path.join(pay, f)], capture_output=True, text=True, check=True).stdout
            bad = [l.split()[-1] for l in und.splitlines() if 'aeabi' in l.lower()]
            if bad:
                raise SystemExit('payload: %s leaves %s undefined (the unit\'s libc has none)' % (f, ' '.join(bad)))
    zpath = os.path.join(out, 'mini-hud-payload-V%s.zip' % version)
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(pay)):
            z.write(os.path.join(pay, f), 'carplay/' + f)
    h = hashlib.sha256(open(zpath, 'rb').read()).hexdigest()
    with open(os.path.join(out, 'SHA256SUMS.txt'), 'w') as f:
        f.write('%s  %s\n' % (h, os.path.basename(zpath)))
    print('payload: %s (%d bytes), librghook-chs.so %d bytes' % (zpath, os.path.getsize(zpath),
                                                                   os.path.getsize(os.path.join(pay, 'librghook-chs.so'))))


if __name__ == '__main__':
    main()
