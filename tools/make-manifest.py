#!/usr/bin/env python3
"""Generate manifest.json: everything the in-extension setup assistant
downloads (URLs, sizes, SHA-256) for each supported Python tag.

PyPI digests come from the PyPI JSON API, for our own wheel
(voice-hold-engine) as for its dependencies; the speech models from the constants pinned in voice_hold_engine.models.
Run from a checkout with ../voice-hold beside it."""
import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
DEV = HERE.parent
TAGS = ['cp312', 'cp313', 'cp314']
PYPI = {
    'sherpa-onnx': '2.0.1',
    'sherpa-onnx-core': '2.0.1',
    'numpy': '2.5.4',
    'dbus-fast': '5.2.0',
}
VOICE_VERSION = '0.7.2'


def pypi(name, version):
    with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json', timeout=30) as f:
        return json.load(f)['urls']


def pick(urls, tag):
    """The manylinux x86_64 wheel for a CPython tag, or the pure one."""
    for u in urls:
        n = u['filename']
        if n.endswith('.whl') and ('manylinux' in n and 'x86_64' in n) and f'-{tag}-{tag}-' in n:
            return u
    for u in urls:
        n = u['filename']
        if n.endswith('py3-none-any.whl') or (n.endswith('.whl') and 'py3-none-manylinux' in n and 'x86_64' in n):
            return u
    raise SystemExit(f'no wheel for {tag} in {[u["filename"] for u in urls]}')


def entry(u):
    return {'name': u['filename'], 'url': u['url'], 'size': u['size'], 'sha256': u['digests']['sha256']}


def main():
    sys.path.insert(0, str(DEV / 'voice-hold' / 'engine' / 'src'))
    from voice_hold_engine import models as vm
    urls = {n: pypi(n, v) for n, v in PYPI.items()}
    voice = pypi('voice-hold-engine', VOICE_VERSION)

    wheels = {}
    for tag in TAGS:
        wheels[tag] = {
            'voice': [entry(pick(voice, tag))] + [entry(pick(urls[n], tag)) for n in ('sherpa-onnx', 'sherpa-onnx-core', 'numpy', 'dbus-fast')],
        }
    def speech(name):
        return {'id': name, 'name': name + '.tar.bz2', 'url': vm.RELEASES + name + '.tar.bz2',
                'size': vm.ASR_MODELS[name]['archive_size'], 'sha256': vm.ASR_MODELS[name]['archive_sha256'],
                'extract': True, 'dir': name}

    vad = {'name': vm.VAD_FILE, 'url': vm.RELEASES + vm.VAD_FILE, 'size': vm.VAD_SIZE,
           'sha256': vm.VAD_SHA256, 'extract': False}
    # `speech`: every model the Installation page offers; the user picks one.
    # `models` is what a Voice Hold before 0.10 installs: the default model
    # and the VAD.
    catalogue = [speech(name) for name in vm.OFFERED]
    default = {k: v for k, v in speech(vm.ASR_NAME).items() if k != 'id'}
    models = [default, vad]

    manifest = {
        'schema': 1,
        'generated': __import__('time').strftime('%Y-%m-%d'),
        'python': {'tags': TAGS, 'min': '3.12'},
        'wheels': wheels,
        'voice': {'version': VOICE_VERSION, 'module': 'voice_hold_engine', 'bus_name': 'org.griffit.VoiceHold', 'models': models,
                  'speech': catalogue, 'vad': vad},
    }
    (HERE / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
    total = sum(e['size'] for e in wheels['cp314']['voice']) + sum(m['size'] for m in models)
    print(f'manifest.json written; voice install for cp314 = {total / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
