#!/usr/bin/env python3
"""Disposable, explicitly synthetic data for screenshots of the real local UI.

No account is authorized, no download runs, and no product response is replaced.
VolumeFixture injects USB identity and a synthetic supported memory-policy host;
its files, application databases and media operations are real.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys
import threading
from types import SimpleNamespace
from unittest import mock
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]

from PIL import Image, ImageDraw
from test_storage import VolumeFixture
from offlinewerk.config import save_config
from offlinewerk.connectors import ConnectorManager
from offlinewerk.instructions import InstructionLibrary
from offlinewerk.library import MediaLibrary
from offlinewerk.manager import Manager
from offlinewerk.photo_import import PhotoImporter
from offlinewerk.platform import AppPlatform, AppState
from offlinewerk.server import LocalServer
from offlinewerk.vault import CredentialVault


def main():
    outbound = []
    original_connect = socket.socket.connect

    def local_only(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6) and address[0] not in ('127.0.0.1', '::1', 'localhost'):
            record = {'host': str(address[0]), 'port': address[1]}
            outbound.append(record)
            print(json.dumps({'backend_external_request': record}), flush=True)
            raise OSError('README capture blocks non-loopback connections')
        return original_connect(sock, address)

    socket.socket.connect = local_only
    fixture = VolumeFixture('runTest')
    fixture.setUp()
    space = mock.patch('offlinewerk.storage.shutil.disk_usage', return_value=SimpleNamespace(
        total=200 * 1024**3, free=100 * 1024**3, used=100 * 1024**3))
    space.start()
    fixture.addCleanup(space.stop)
    store = fixture.storage
    AppPlatform(store).migrate()
    instructions = InstructionLibrary(store)
    instructions.install_bundled()
    for filename, selected in (('preparedness-basics.json', 'household-outage-plan'),
                               ('outdoors-basics.json', 'tent-and-tarp-practice'),
                               ('repair-basics.json', 'equipment-triage')):
        pack = json.loads((ROOT / 'catalogs/instructions' / filename).read_text())
        lesson = next(item for item in pack['lessons'] if item['id'] == selected)
        instructions.save_progress(pack['id'], selected, {
            'completed_steps': [item['id'] for item in lesson['steps'][:2]],
            'checked_items': [lesson['checklist'][0]['id']], 'answers': {},
            'note': 'DEMO · Saved practice record / Gespeicherte Beispielübung. Synthetic personal data, not a practical qualification / Synthetische persönliche Daten, kein Befähigungsnachweis.',
        }, 0, language='en')

    for app, title, note in (
        ('knowledge', 'DEMO · Personal reference shelf', 'Synthetic example: keep chosen manuals, public-domain books and useful reference notes together. No knowledge archive has been downloaded in this demonstration.'),
        ('maps', 'DEMO · A route to practise', 'Synthetic personal note: choose a short familiar route and test the installed map collection before relying on it. No map files or navigation results are simulated.'),
        ('preparedness', 'DEMO · Household practice', 'Synthetic personal reminder: review the household plan together and record what needs attention.'),
        ('outdoors', 'DEMO · Before the next trip', 'Synthetic personal reminder: inspect the packed equipment and practise setup in a suitable safe location.'),
        ('repair', 'DEMO · Equipment documents', 'Synthetic personal record: keep the manufacturer instructions with each device.'),
    ):
        AppState(store, app).put_record('note', 'demo-reference', {'title': title, 'text': note}, expected_revision=0)

    documents = store.safe_path('library/documents')
    documents.mkdir(parents=True, exist_ok=True)
    (documents / 'DEMO-household-notes.txt').write_text(
        'OFFLINEWERK · SYNTHETIC DEMO FILE\n\n'
        'This text was generated for the README screenshots.\n'
        'It is not a real household record or a safety instruction.\n\n'
        'Collection ideas\n'
        '  • Equipment manuals\n'
        '  • Personal reference notes\n'
        '  • Locally saved documents\n', encoding='utf-8')
    (documents / 'DEMO-inventory.csv').write_text('example_id,description\ndemo-1,Synthetic notebook record\ndemo-2,Synthetic storage record\n', encoding='utf-8')

    music = store.safe_path('library/music')
    music.mkdir(parents=True, exist_ok=True)
    with wave.open(str(music / 'DEMO-synthesized-tones.wav'), 'wb') as audio:
        rate = 16000
        audio.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        audio.writeframes(b''.join(struct.pack('<h', int(1800 * math.sin(2 * math.pi * 220 * i / rate))) for i in range(rate * 12)))
    pictures = store.safe_path('library/pictures')
    pictures.mkdir(parents=True, exist_ok=True)
    media = []
    for index, color in enumerate(((24, 73, 61), (36, 87, 107), (137, 92, 48)), 1):
        picture = Image.new('RGB', (960, 600), color)
        draw = ImageDraw.Draw(picture)
        draw.rounded_rectangle((64, 64, 896, 536), radius=36, outline=(221, 237, 223), width=5)
        draw.ellipse((355, 135, 605, 385), fill=(138, 201, 175))
        draw.text((96, 454), 'OFFLINEWERK / SYNTHETIC DEMO ' + str(index), fill=(255, 255, 255), font_size=25)
        target = pictures / ('DEMO-generated-image-' + str(index) + '.png')
        picture.save(target)
        media.append(target)

    videos = store.safe_path('library/videos')
    videos.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-nostdin', '-f', 'lavfi',
                    '-i', 'testsrc2=size=640x360:rate=12', '-t', '6', '-an', '-c:v', 'libvpx-vp9',
                    '-b:v', '250k', str(videos / 'DEMO-generated-test-pattern.webm')], check=True, timeout=60)

    archive_path = store.safe_path('work/DEMO-takeout-001.zip')
    with zipfile.ZipFile(archive_path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for index, target in enumerate(media, 1):
            prefix = 'Takeout/Google Photos/DEMO album/' + target.name
            archive.writestr(prefix, target.read_bytes())
            archive.writestr(prefix + '.json', json.dumps({'title': target.name, 'description': 'Synthetic README fixture; no real photo account.', 'photoTakenTime': {'timestamp': str(1767225600 + index * 3600)}}))
    PhotoImporter(store, 'photos-demo').import_archives([{'part': 1, 'path': str(archive_path)}], 'demo-baseline', 1,
        complete_export=True, scope='selected-albums')
    library = MediaLibrary(store)
    library.scan(limit=1000)
    for connection in (
        {'id': 'demo-drive', 'provider': 'drive', 'label': 'DEMO · Selected Drive folder', 'remote': 'demo-drive:Documents'},
        {'id': 'demo-onedrive', 'provider': 'onedrive', 'label': 'DEMO · Selected OneDrive folder', 'remote': 'demo-onedrive:Archive'},
    ):
        ConnectorManager(store, CredentialVault(store)).save_connection({**connection, 'enabled': False, 'on_login': False})

    host = fixture.base / 'demo-host.json'
    save_config(store, host)
    manager = Manager(host, storage_factory=lambda: store, volumes=lambda: [])
    server = LocalServer(0, manager, 'readme-capture-disposable-local-session')
    metadata = {
        'port': server.server_address[1], 'token': server.token,
        'fixture': 'tests.test_storage.VolumeFixture',
        'synthetic': ['USB mount identity', '200 GiB capacity / 100 GiB free', 'qualified memory-policy probe',
                      'personal notes and partial practice records', 'generated PNGs, WAV and WebM test pattern',
                      'Takeout-style ZIP', 'unauthorized disabled cloud connections'],
        'real': ['LocalServer', 'Manager', 'SQLite databases', 'AppPlatform migration', 'bundled original practice guides',
                 'media indexing', 'photo archive verification and import', 'local HTTP UI'],
        'no_live_accounts': True, 'network_policy': 'non-loopback socket connections blocked',
        'archive': str(archive_path), 'source_files_unchanged': True,
    }
    print(json.dumps(metadata), flush=True)
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
    try:
        server.serve_forever()
    finally:
        server.server_close()
        print(json.dumps({'backend_external_requests': outbound}), flush=True)
        fixture.doCleanups()


if __name__ == '__main__':
    main()
