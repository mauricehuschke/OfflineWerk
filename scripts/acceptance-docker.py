#!/usr/bin/env python3
"""Run actual package lifecycle checks in a disposable, offline Docker container.

This program never installs packages on the caller's host. Only a new report
directory is writable from the container; baseline/bundle/trust are read-only.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def canonical_path(value, *, directory):
    path = Path(value).absolute()
    if path != path.resolve() or any(char in str(path) for char in (',', '\n', '\r', '\x00')):
        raise ValueError('Inputs need direct paths without symlinks, commas or line breaks.')
    if directory and not path.is_dir() or not directory and not path.is_file():
        raise ValueError('An input path is missing or has the wrong type.')
    return path


def arguments(args, image_id):
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', image_id):
        raise ValueError('Docker must resolve the image to its immutable ID.')
    baseline = canonical_path(args.baseline, directory=True)
    bundle = canonical_path(args.bundle, directory=True)
    trust = canonical_path(args.trust, directory=False)
    if trust.is_relative_to(bundle):
        raise ValueError('The independently selected trust file must be outside the update bundle.')
    output = Path(args.output).absolute()
    if output != output.resolve() or not output.is_dir() or any(c in str(output) for c in (',', '\n', '\r')):
        raise ValueError('Output needs a real directory without mount-option separators.')
    command = ['docker', 'run', '--rm', '--network=none', '--pids-limit=256', '--memory=3g', '--cpus=2',
               '--security-opt=no-new-privileges', '--cap-drop=ALL']
    for capability in ('CHOWN', 'DAC_OVERRIDE', 'FOWNER', 'SETUID', 'SETGID'):
        command.append('--cap-add=' + capability)
    command += ['--tmpfs', '/data:rw,mode=700,size=8g', '--tmpfs', '/tmp:rw,mode=1777,size=256m']
    for source, target in ((baseline, '/baseline'), (bundle, '/bundle'), (trust, '/fixture-trust.json'),
                           (ROOT/'docker/acceptance', '/acceptance')):
        command += ['--mount', f'type=bind,src={source},dst={target},readonly']
    command += ['--mount', f'type=bind,src={output},dst=/results',
                '--env', 'OFFLINEWERK_DISPOSABLE_ACCEPTANCE=package-lifecycle-v1',
                '--env', 'REPORT_UID=' + str(os.getuid()), '--env', 'REPORT_GID=' + str(os.getgid()),
                image_id, '/usr/bin/python3', '-I', '/acceptance/lifecycle.py', 'run']
    return command


def run(args, *, runner=subprocess.run):
    output = Path(args.output).absolute()
    if output.parent != output.parent.resolve() or not output.parent.is_dir():
        raise ValueError('The output parent must be an existing real directory.')
    output.mkdir(mode=0o700)  # Existing/nonempty paths are never reused.
    report = {'schema_version': 1, 'recorded_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'scope': 'disposable-debian-package-lifecycle', 'status': 'not-run',
              'host_packages_modified': False, 'physical_hardware_tested': False,
              'desktop_polkit_tested': False, 'public_release_approved': False}
    code = 2
    try:
        canonical_path(args.baseline, directory=True)
        canonical_path(args.bundle, directory=True)
        canonical_path(args.trust, directory=False)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,255}', args.image):
            raise ValueError('Invalid Docker image reference.')
        if not shutil.which('docker'):
            report.update(status='unavailable', reason='Docker executable is unavailable; no lifecycle commands ran.')
            return 2
        host = os.environ.get('DOCKER_HOST')
        if host is None:
            context = runner(['docker', 'context', 'inspect', '--format', '{{json .Endpoints.docker.Host}}'],
                             check=True, capture_output=True, text=True, timeout=30)
            host = json.loads(context.stdout)
        if not isinstance(host, str) or not host.startswith(('unix://', 'npipe://')):
            raise ValueError('Use a local Docker Engine/Desktop context; remote bind mounts are not supported.')
        inspected = runner(['docker', 'image', 'inspect', args.image], check=True,
                           capture_output=True, text=True, timeout=30)
        image = json.loads(inspected.stdout)
        if not isinstance(image, list) or len(image) != 1:
            raise ValueError('Docker image identity is ambiguous.')
        image = image[0]
        if image.get('Config', {}).get('Labels', {}).get('org.offlinewerk.acceptance') != 'package-lifecycle-v1':
            raise ValueError('Build the dedicated docker/acceptance image first.')
        report['image'] = {key: image.get(key) for key in ('Id', 'RepoDigests', 'Architecture', 'Os')}
        command = arguments(args, image['Id'])
        # Refuse deleting/overwriting report bytes created by another process.
        with (output/'container.log').open('x') as log:
            result = runner(command, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                            check=False, timeout=1800)
        report['container_exit_code'] = result.returncode
        path = output/'lifecycle.json'
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= 2*1024*1024:
            raw = path.read_bytes()
            inner = json.loads(raw)
            report['lifecycle_report_sha256'] = hashlib.sha256(raw).hexdigest()
            report['status'] = 'passed' if result.returncode == 0 and inner.get('status') == 'passed' else 'failed'
        else:
            report['status'] = 'failed'
            report['reason'] = 'The container supplied no bounded lifecycle result.'
        code = 0 if report['status'] == 'passed' else 2
        return code
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report.update(status='failed', reason=str(error) if isinstance(error, ValueError) else type(error).__name__)
        return 2
    finally:
        path = output/'runner.json'
        with path.open('x') as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        print(json.dumps(report, indent=2, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='Complete older package build directory')
    parser.add_argument('--bundle', type=Path, required=True, help='New signed code/content bundle')
    parser.add_argument('--trust', type=Path, required=True, help='Independently selected public trust policy')
    parser.add_argument('--output', type=Path, required=True, help='New report directory')
    parser.add_argument('--image', default='offlinewerk-acceptance:local')
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError) as error:
        print(json.dumps({'status': 'failed', 'reason': str(error)}), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
