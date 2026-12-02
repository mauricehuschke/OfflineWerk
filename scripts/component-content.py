#!/usr/bin/env python3
"""Build bounded, non-executable content update artifacts from reviewed local data."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offlinewerk.components import (CONTENT_SUFFIXES, MAX_ARTIFACT, MAX_METADATA, MAX_UNPACKED,
                                    REPOSITORY, _archive_members, _version, canonical, compatible, decode, digest_file, read_regular)
from offlinewerk.errors import OfflineError
from offlinewerk.instructions import validate_instruction_payload, validate_pack
from offlinewerk.platform import APP_IDS
from offlinewerk.storage import identifier


def build(output, *, guide=None, manifest=None, files=None, revision, approvals=None, review_trust=None):
    output = Path(output).absolute()
    if output != output.resolve() or output.exists():
        raise ValueError('Use a new content output directory; existing data is preserved.')
    if not isinstance(revision, str) or not revision or len(revision) > 256:
        raise ValueError('Declare the exact reviewed source revision.')
    inputs = {}
    if guide is not None:
        raw = read_regular(Path(guide).absolute())
        pack = validate_pack(decode(raw))
        inputs['pack.json'] = raw
        if approvals:
            inputs['approvals.json'] = read_regular(Path(approvals).absolute())
        item = {'id': pack['id'], 'app_id': pack['app_id'], 'version': pack['version'],
                'source': {'license': pack['license']['spdx'], 'url': 'https://github.com/' + REPOSITORY,
                           'revision': revision}}
    else:
        if manifest is None or files is None or approvals is not None:
            raise ValueError('Choose --guide, or a content --manifest and --files directory.')
        item = decode(read_regular(Path(manifest).absolute()))
        if not isinstance(item, dict) or set(item) != {'id', 'app_id', 'version', 'source'}:
            raise ValueError('Generic content metadata must declare id, app_id, version and source only.')
        if not isinstance(item['source'], dict) or set(item['source']) != {'license','url','revision'}:
            raise ValueError('Public content source metadata contains only license, url and revision.')
        directory = Path(files).absolute()
        if directory != directory.resolve() or not directory.is_dir():
            raise ValueError('Use a regular content directory without symlink parents.')
        for path in sorted(directory.rglob('*')):
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise ValueError('Content cannot include symbolic links or special files.')
            if path.is_file():
                relative = path.relative_to(directory).as_posix()
                if path.suffix.lower() not in CONTENT_SUFFIXES:
                    raise ValueError('Content cannot include executable or unsupported files: ' + relative)
                if path.stat().st_size > MAX_ARTIFACT:
                    raise ValueError('Split large source files into independently reviewed content packs.')
                inputs[relative] = path
        if item['source'].get('revision') != revision:
            raise ValueError('The supplied source revision differs from the content declaration.')
    identifier(item.get('id')); identifier(item.get('app_id'))
    _version(item.get('version'))
    if not all(isinstance(item['source'].get(key), str) and 0 < len(item['source'][key]) <= 2048 for key in ('license','url','revision')):
        raise ValueError('Bounded public license, source URL and revision are required.')
    code_ids = {entry['id'] for entry in json.loads((ROOT/'profiles/component-packages.json').read_text())['components']}
    if item['id'] in code_ids or item['app_id'] not in APP_IDS:
        raise ValueError('Content must use a distinct ID and an existing owning application.')
    if not inputs:
        raise ValueError('A content pack must contain actual files.')
    total = sum(len(value) if isinstance(value, bytes) else value.stat().st_size for value in inputs.values())
    if len(inputs) > 100000 or total > MAX_UNPACKED or sum(len(name.encode()) + 160 for name in inputs) > MAX_METADATA - 32768:
        raise ValueError('The expanded content exceeds the reader limits.')
    # Identity/schema compatibility is validated before creating the output.
    item.update({'type': 'content', 'architectures': ['all'], 'base': 'debian-13', 'core_api': [1, 1],
                 'data_layout': [2, 2], 'state_schema': {'read': [1, 1], 'write': [1, 1], 'after': 1},
                 'content_schema': 1, 'dependencies': [], 'migration': 'none',
                 'requires_capabilities': ['sqlite-app-state-v1', 'data-layout-v2', 'ed25519-components-v1']})
    compatible(item, {}, arch='amd64'); compatible(item, {}, arch='arm64')
    output.mkdir(parents=True, mode=0o755)
    artifact = output / f"{item['id']}_{item['version']}.zip"
    if artifact.parent != output or artifact.name in {'.', '..'}:
        raise ValueError('The content version must be filename-safe.')
    with zipfile.ZipFile(artifact, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, value in inputs.items():
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            with archive.open(info, 'w') as destination:
                if isinstance(value, bytes):
                    destination.write(value)
                else:
                    with value.open('rb') as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b''):
                            destination.write(chunk)
    size = artifact.stat().st_size
    if size < 1 or size > MAX_ARTIFACT:
        raise ValueError('The compressed content exceeds the transport limit.')
    digest, actual_size = digest_file(artifact)
    if actual_size != size:
        raise ValueError('The content artifact changed during verification.')
    item['artifact'] = {'file': artifact.name, 'bytes': size, 'sha256': digest}
    # The editable content and its license are its corresponding source.
    item['source'].update({'archive': artifact.name, 'archive_sha256': digest, 'archive_bytes': size})
    _archive_members(artifact)
    if item['id'].startswith('guide-') or item['app_id'] == 'first-aid':
        kwargs = {'trust_owner': os.getuid()}
        if review_trust:
            kwargs['review_trust'] = Path(review_trust).absolute()
        validate_instruction_payload(item, artifact, **kwargs)
    result = {'schema_version': 1, 'components': [item], 'executable_code': False}
    (output / 'content.json').write_bytes(canonical(result) + b'\n')
    return {'output': str(output), 'component': item['id'], 'version': item['version'], 'sha256': digest,
            'signed': False, 'clinical_approval_created': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--guide', type=Path)
    group.add_argument('--manifest', type=Path)
    parser.add_argument('--files', type=Path)
    parser.add_argument('--approvals', type=Path)
    parser.add_argument('--review-trust', type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(build(args.output, guide=args.guide, manifest=args.manifest, files=args.files,
                               revision=args.revision, approvals=args.approvals, review_trust=args.review_trust), indent=2))
        return 0
    except (OfflineError, OSError, ValueError, KeyError, TypeError) as error:
        print('OfflineWerk content authoring: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
