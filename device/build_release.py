#!/usr/bin/env python3
"""Builds a Wide View payload with the MINI custom plugin's own build: its workflow's steps, in order, from its checkout.

    python3 device/build_release.py <MINI-Custom-App-Installer checkout> <version>

Runs .github/workflows/build-hud-release.yml's steps from 'Unpack upstream source' to 'Assemble payload' in that checkout
(the same patch chain, tests, menu patches and payload format as an "MINI용 커스텀" release), with one step added right before
'Build plugin from source': device/hud_wide.py (the junction view picture). Output: <checkout>/out/mini-hud-payload-V<version>.zip
and SHA256SUMS.txt. Needs clang, ld.lld, zsh, zip, mksh, python3 with PyYAML and Pillow, and fonts/ (tools/fetch_fonts.sh).
"""
import os
import subprocess
import sys
import tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    repo, version = os.path.abspath(sys.argv[1]), sys.argv[2]
    subprocess.run([sys.executable, os.path.join(HERE, 'gen_assets.py')], check=True)
    wf = yaml.safe_load(open(os.path.join(repo, '.github/workflows/build-hud-release.yml'), encoding='utf-8'))
    env = dict(os.environ)
    env.update(IN_DEBUG_CAPS='false', IN_KOREAN='true', IN_LAYOUT_VALUES='', IN_MINI_MENU='true',
               IN_UPSTREAM_ZIP='upstream/nbtevo-carplay-advanced-1.6.5.zip', IN_VERSION=version)
    started = False
    for st in wf['jobs']['build']['steps']:
        name = st.get('name', '')
        started = started or name.startswith('Unpack upstream source')
        if not started or 'run' not in st:
            continue
        if name.startswith('Move menu to ConnectedDrive'):
            print('== Wide View (device/ko_wide.py: the menu in Korean)', flush=True)
            subprocess.run([sys.executable, os.path.join(HERE, 'ko_wide.py'), os.path.join(repo, env['ROOT'], 'plugin')], check=True)
        if name.startswith('Build plugin from source'):
            print('== Wide View (device/hud_wide.py)', flush=True)
            subprocess.run([sys.executable, os.path.join(HERE, 'hud_wide.py'), os.path.join(repo, env['ROOT'])], check=True)
        genv = tempfile.NamedTemporaryFile('w', delete=False)
        genv.close()
        env['GITHUB_ENV'] = genv.name
        print('== ' + name, flush=True)
        r = subprocess.run(['bash', '-e', '-c', st['run']], cwd=repo, env=env)
        for line in open(genv.name, encoding='utf-8'):
            if '=' in line:
                k, v = line.rstrip('\n').split('=', 1)
                env[k] = v
        os.unlink(genv.name)
        if r.returncode:
            sys.exit('step failed: ' + name)
        if name.startswith('Assemble payload'):
            break
    print('payload: %s/out/mini-hud-payload-V%s.zip' % (repo, version))


if __name__ == '__main__':
    main()
