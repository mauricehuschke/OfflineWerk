#!/usr/bin/env python3
"""Prepare, verify and publish cumulative signed OfflineWerk update channels.

Preparation and verification are offline. Publication is an explicit GitHub write,
serialised by a repository ref lock; it never creates production signing keys.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offlinewerk.components import (CODE_TYPES, MAX_ARTIFACT, REPOSITORY, _archive_members, _http_open,
                                    canonical, compatible, decode, digest_file, read_regular,
                                    verify_envelope, version_compare)
from offlinewerk.errors import OfflineError
from offlinewerk.storage import identifier

API = 'repos/' + REPOSITORY
ALLOWED_LOCAL = {'catalog.unsigned.json', 'release-plan.json', 'workflow-result.json', 'OfflineWerk-LICENSE', 'SHA256SUMS'}


def load_tool(name, root=ROOT):
    spec = importlib.util.spec_from_file_location('offlinewerk_' + name.replace('-', '_'), Path(root) / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def policy(path):
    return load_tool('component-release').validate_policy(decode(read_regular(Path(path).absolute())))


def safe_dir(path, *, new=False):
    path = Path(path).absolute()
    if path != path.resolve() or (path.exists() if new else not path.is_dir()):
        raise ValueError('Use a new directory without symbolic links.' if new else 'A regular bundle directory is required.')
    return path


def filename(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+~-]{0,240}', value):
        raise ValueError('Release assets require plain bounded filenames.')
    return value


def fingerprint(signed):
    return hashlib.sha256(canonical(signed)).hexdigest()


def release_tag(channel, sequence):
    identifier(channel)
    if type(sequence) is not int or sequence < 1:
        raise ValueError('Use a positive release sequence.')
    return f'updates-{channel}-{sequence}'


def asset_url(tag, name):
    filename(tag); filename(name)
    return f'https://github.com/{REPOSITORY}/releases/download/{tag}/{name}'


def envelope(path, trust, *, historical=False, now=None):
    value = decode(read_regular(Path(path).absolute()))
    current = int(time.time() if now is None else now)
    check_at = current
    if historical:
        signed = value.get('signed', {})
        if type(signed.get('issued_at')) is not int or signed['issued_at'] > current + 300 or type(signed.get('expires_at')) is not int:
            raise ValueError('The previous catalog has invalid or future dates.')
        # An expired catalog may supply a verified historical baseline, never a
        # new installation. Current trust/revocations still apply to signatures.
        check_at = min(current, signed['expires_at'] - 1)
    verify_envelope(value, trust, now=check_at)
    return value


def required_files(signed):
    required = {}
    for item in signed['components']:
        artifact = item['artifact']; name = filename(artifact['file'])
        entry = {'sha256': artifact['sha256'], 'bytes': artifact['bytes'], 'url': artifact.get('url')}
        if name in required and required[name] != entry:
            raise ValueError('Conflicting artifact filenames in cumulative catalog.')
        required[name] = entry
        source = item['source']
        if not all(key in source for key in ('archive', 'archive_sha256', 'archive_bytes', 'archive_url')):
            raise ValueError('Every release component must include exact downloadable corresponding-source bytes.')
        source_name = filename(source['archive'])
        source_entry = {'sha256': source['archive_sha256'], 'bytes': source['archive_bytes'], 'url': source['archive_url']}
        if (not re.fullmatch(r'[a-f0-9]{64}', source_entry['sha256']) or type(source_entry['bytes']) is not int
                or not 1 <= source_entry['bytes'] <= MAX_ARTIFACT):
            raise ValueError('Corresponding source hash/size is invalid or exceeds release transport limits.')
        if source_name in required and required[source_name] != source_entry:
            raise ValueError('Conflicting source filenames in cumulative catalog.')
        required[source_name] = source_entry
    for name, record in required.items():
        url = record['url']
        parsed = urllib.parse.urlsplit(url) if isinstance(url, str) else None
        if (not parsed or parsed.scheme != 'https' or parsed.netloc != 'github.com' or parsed.query or parsed.fragment
                or not re.fullmatch('/' + re.escape(REPOSITORY) + r'/releases/download/updates-[a-z][a-z0-9-]*-[1-9][0-9]*/' + re.escape(name), parsed.path)):
            raise ValueError('Release artifacts and sources require immutable OfflineWerk sequence URLs.')
    return required


def verify_bundle(bundle, trust_file, *, historical=False, now=None):
    bundle = safe_dir(bundle)
    trust = policy(trust_file)
    value = envelope(bundle / 'catalog.json', trust, historical=historical, now=now)
    signed = value['signed']; required = required_files(signed)
    for name, record in required.items():
        path = bundle / name
        if path.is_symlink() or not path.is_file() or digest_file(path) != (record['sha256'], record['bytes']):
            raise ValueError('A signed artifact/source is missing or changed: ' + name)
    installed = {}
    for item in signed['components']:
        compatible(item, installed, arch='amd64'); compatible(item, installed, arch='arm64')
        installed[item['id']] = item
        path = bundle / filename(item['artifact']['file'])
        if item['type'] in CODE_TYPES:
            raw = subprocess.check_output(['dpkg-deb', '--field', str(path), 'Package', 'Version', 'Architecture'], text=True, timeout=30)
            control = dict(line.split(': ', 1) for line in raw.splitlines() if ': ' in line)
            if control != {'Package': item['package'], 'Version': item['version'], 'Architecture': 'all'} or 'all' not in item['architectures']:
                raise ValueError('Published code must match actual all-architecture Debian control identity.')
        else:
            _archive_members(path)
    allowed = set(required) | ALLOWED_LOCAL | {'catalog.json', 'catalog-amd64.json', 'catalog-arm64.json'}
    for path in bundle.iterdir():
        if path.is_symlink() or not path.is_file() or path.name not in allowed:
            raise ValueError('Unexpected bundle file; private keys and unrelated data must never be published: ' + path.name)
        if path.name.startswith('catalog-') and path.read_bytes() != (bundle / 'catalog.json').read_bytes():
            raise ValueError('Architecture catalog aliases must contain the same validated all-architecture envelope.')
    return {'schema_version': 1, 'state': 'verified', 'channel': signed['channel'], 'sequence': signed['sequence'],
            'tag': release_tag(signed['channel'], signed['sequence']), 'catalog_sha256': fingerprint(signed),
            'components': len(signed['components']), 'architectures': ['amd64', 'arm64'], 'files': sorted(required),
            'historical_baseline_only': historical, 'os_image_required': False}


def ordered_components(by_id):
    result, visiting, completed = [], set(), set()
    def visit(name):
        if name in completed: return
        if name in visiting: raise ValueError('Cumulative component dependencies contain a cycle.')
        visiting.add(name)
        for dependency in by_id[name].get('dependencies', []):
            if dependency['id'] not in by_id:
                raise ValueError('Cumulative catalog lacks dependency: ' + dependency['id'])
            visit(dependency['id'])
        visiting.remove(name); completed.add(name); result.append(by_id[name])
    for name in sorted(by_id): visit(name)
    return result


def prepare(output, trust_file, *, channel, sequence, packages=None, content=(), previous=None,
            selected=None, valid_days=90, source_root=ROOT, issued_at=None, revocations=None):
    output = safe_dir(output, new=True)
    trust = policy(trust_file)
    tag = release_tag(channel, sequence)
    if type(valid_days) is not int or not 1 <= valid_days <= 366:
        raise ValueError('Choose a validity period of 1–366 days.')
    issued = int(time.time()) if issued_at is None else issued_at
    if type(issued) is not int or issued < 0: raise ValueError('Invalid issuance timestamp.')
    by_id, paths, withdrawn, previous_hash = {}, {}, [], None
    if previous:
        previous = safe_dir(previous)
        verify_bundle(previous, trust_file, historical=True, now=issued)
        old = envelope(previous/'catalog.json', trust, historical=True, now=issued)['signed']
        if old['channel'] != channel or sequence <= old['sequence']:
            raise ValueError('A cumulative channel release must strictly increase its own sequence.')
        previous_hash = fingerprint(old)
        by_id = {item['id']: copy.deepcopy(item) for item in old['components']}
        withdrawn = copy.deepcopy(old['revoked'])
        paths = {name: previous/name for name in required_files(old)}
    additions = []
    source_commit = subprocess.run(['git', '-C', str(source_root), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=False).stdout.strip()
    with tempfile.TemporaryDirectory(prefix='offlinewerk-catalog-') as scratch:
        if packages:
            candidates = Path(scratch)/'packages'
            load_tool('component-catalog').prepare(packages, candidates, channel=channel, sequence=sequence,
                valid_days=valid_days, selected=selected, source_root=source_root, issued_at=issued)
            raw = decode(read_regular(candidates/'catalog.unsigned.json'))
            for item in raw['components']:
                source = item['source']; archive = candidates/source['archive']
                source_name = 'offlinewerk-source-' + source['archive_sha256'] + '.tar.xz'
                source.update({'archive': source_name, 'archive_bytes': archive.stat().st_size, 'archive_url': asset_url(tag, source_name)})
                additions.append((item, candidates/item['artifact']['file'], archive))
        elif selected:
            raise ValueError('--component selects code packages and requires --packages.')
        for directory in content:
            directory = safe_dir(directory)
            receipt = decode(read_regular(directory/'content.json'))
            if receipt.get('schema_version') != 1 or not isinstance(receipt.get('components'), list):
                raise ValueError('Invalid authored content receipt.')
            for item in receipt['components']:
                item = copy.deepcopy(item)
                if item.get('type') != 'content': raise ValueError('Content receipts cannot publish executable components.')
                artifact = directory/filename(item['artifact']['file'])
                if digest_file(artifact) != (item['artifact']['sha256'], item['artifact']['bytes']):
                    raise ValueError('Authored content changed after its receipt.')
                source = item['source']; source_name = filename(source['archive'])
                source['archive_url'] = asset_url(tag, source_name)
                additions.append((item, artifact, directory/source_name))
        if not additions and not revocations and not previous:
            raise ValueError('Supply code, authored data or explicit version withdrawals.')
        seen = set()
        for item, artifact, source in additions:
            name = item['id']
            if name in seen: raise ValueError('A component was supplied more than once.')
            seen.add(name)
            old = by_id.get(name)
            if old:
                if old['type'] != item['type'] or old['app_id'] != item['app_id']:
                    raise ValueError('Component identity/owning application cannot change.')
                if version_compare(item['version'], 'eq', old['version']):
                    if item['artifact']['sha256'] != old['artifact']['sha256'] or item['artifact']['bytes'] != old['artifact']['bytes']:
                        raise ValueError('Changed bytes require a new version: ' + name)
                    continue
                if not version_compare(item['version'], 'gt', old['version']):
                    raise ValueError('Component downgrades are not publishable: ' + name)
            item['artifact']['url'] = asset_url(tag, item['artifact']['file'])
            for filename_, path in ((item['artifact']['file'], artifact), (item['source']['archive'], source)):
                filename(filename_)
                if filename_ in paths and digest_file(paths[filename_]) != digest_file(path):
                    raise ValueError('Cumulative asset filename collides with different bytes.')
                paths[filename_] = path
            by_id[name] = item
        if revocations:
            for entry in revocations:
                if not isinstance(entry, dict) or set(entry) != {'id', 'type', 'version'}:
                    raise ValueError('Withdrawals must declare exact id, type and version.')
                if entry not in withdrawn: withdrawn.append(copy.deepcopy(entry))
                current = by_id.get(entry['id'])
                if current and current['type'] == entry['type'] and current['version'] == entry['version']:
                    del by_id[entry['id']]
        signed = {'schema_version':1, 'repository':REPOSITORY, 'channel':channel, 'sequence':sequence,
                  'issued_at':issued, 'expires_at':issued+valid_days*86400,
                  'components':ordered_components(by_id), 'revoked':withdrawn}
        installed = {}
        for item in signed['components']:
            compatible(item, installed, arch='amd64'); compatible(item, installed, arch='arm64')
            installed[item['id']] = item
        required = required_files(signed)
        output.mkdir(parents=True)
        for name, record in required.items():
            source = paths[name]
            if digest_file(source) != (record['sha256'], record['bytes']):
                raise ValueError('Component/source bytes changed during preparation.')
            shutil.copyfile(source, output/name)
            if digest_file(output/name) != (record['sha256'], record['bytes']):
                raise ValueError('Copied release bytes do not match their source.')
        (output/'catalog.unsigned.json').write_bytes(canonical(signed)+b'\n')
        plan = {'schema_version':1, 'repository':REPOSITORY, 'channel':channel, 'sequence':sequence, 'tag':tag,
                'source_commit':source_commit, 'previous_catalog_sha256':previous_hash,
                'catalog_sha256':fingerprint(signed), 'source_licenses_require_review':True,
                'signatures_required':True, 'public_release_approved':False}
        (output/'release-plan.json').write_bytes(canonical(plan)+b'\n')
    return {**plan, 'output':str(output), 'components':len(by_id), 'state':'unsigned-review-required'}


class GitHub:
    """GitHub CLI uses its configured token; secrets never enter arguments/logs."""
    def __init__(self, runner=subprocess.run): self.runner = runner

    def api(self, method, path, data=None, *, missing=False):
        command = ['gh','api','--hostname','github.com','--method',method,'--include',
                   '-H','Accept: application/vnd.github+json','-H','X-GitHub-Api-Version: 2022-11-28',path]
        if data is not None: command += ['--input','-']
        result = self.runner(command, input=canonical(data).decode() if data is not None else None,
                             capture_output=True,text=True,timeout=60,check=False)
        raw = result.stdout.replace('\r\n','\n')
        header, _, body = raw.partition('\n\n')
        match = re.match(r'HTTP/[^ ]+ (\d{3})',header)
        status = int(match[1]) if match else None
        if missing and status == 404: return None
        if result.returncode or status is None or not 200 <= status < 300:
            raise ValueError(f'GitHub {method} failed (HTTP {status or "unknown"}); no success is claimed. Check authentication, permissions and the retained release/lock state.')
        return decode(body.encode()) if body.strip() else None

    def release(self, tag): return self.api('GET', API+'/releases/tags/'+filename(tag),missing=True)

    def assets(self, release):
        result = []
        for page in range(1,12):
            batch = self.api('GET',API+f"/releases/{release['id']}/assets?per_page=100&page={page}")
            if not isinstance(batch,list): raise ValueError('Invalid GitHub release-asset listing.')
            result += batch
            if len(batch)<100: return result
        raise ValueError('Release asset listing exceeds the supported bound.')

    def catalog(self, release):
        assets = self.assets(release)
        matches = []
        for name in ('catalog.json','catalog-amd64.json','catalog-arm64.json'):
            matches = [asset for asset in assets if asset['name']==name]
            if matches: break
        if len(matches)!=1: raise ValueError('The existing channel has no unique signed catalog; repair its interrupted publication explicitly.')
        asset = matches[0]
        if asset.get('size',0)>2*1024**2: raise ValueError('Channel catalog exceeds its bound.')
        with tempfile.TemporaryDirectory(prefix='offlinewerk-channel-') as folder:
            target = Path(folder)/'catalog.json'
            self.download(asset,target)
            return decode(read_regular(target))

    def download(self, asset, target):
        with Path(target).open('xb') as output:
            result = self.runner(['gh','api','--hostname','github.com',API+f"/releases/assets/{asset['id']}",
                                  '-H','Accept: application/octet-stream'], stdout=output,stderr=subprocess.PIPE,timeout=900,check=False)
        if result.returncode: raise ValueError('GitHub asset download failed; the partial file is not trusted.')
        if Path(target).stat().st_size != asset['size']: raise ValueError('GitHub asset byte length differs from its metadata.')

    def lock(self, channel, commit):
        record = self.api('POST',API+'/git/tags',{'tag':'offlinewerk-publisher-lock-'+channel,
              'message':'Exclusive OfflineWerk publication '+str(uuid.uuid4()),'object':commit,'type':'commit'})
        ref = 'refs/tags/offlinewerk-publish-lock-'+channel
        self.api('POST',API+'/git/refs',{'ref':ref,'sha':record['sha']})
        return record['sha']

    def unlock(self, channel, lock):
        path = API+'/git/refs/tags/offlinewerk-publish-lock-'+channel
        current = self.api('GET',API+'/git/ref/tags/offlinewerk-publish-lock-'+channel)
        if current.get('object',{}).get('sha')!=lock:
            raise ValueError('Publication lock ownership changed; it was not removed.')
        self.api('DELETE',path)

    def create(self, tag, commit, *, channel=False):
        return self.api('POST',API+'/releases',{'tag_name':tag,'target_commitish':commit,'name':tag,'draft':True,
            'prerelease':True,'make_latest':'false','body':('Signed cumulative OfflineWerk component update channel. '
                'Not an operating-system installation image. Verify catalog signatures before installing.')})

    def upload(self, release, path):
        result = self.runner(['gh','release','upload',release['tag_name'],str(path),'--repo',REPOSITORY],
                             capture_output=True,text=True,timeout=900,check=False)
        if result.returncode: raise ValueError('GitHub asset upload failed; immutable assets were not overwritten. Re-run the same verified bundle to inspect/resume.')

    def delete_asset(self, asset): self.api('DELETE',API+f"/releases/assets/{asset['id']}")
    def expose(self, release): return self.api('PATCH',API+f"/releases/{release['id']}",{'draft':False,'make_latest':'false'})


def check_remote_catalog(value, trust, *, now=None):
    with tempfile.TemporaryDirectory(prefix='offlinewerk-catalog-check-') as folder:
        path = Path(folder)/'catalog.json'; path.write_bytes(canonical(value))
        return envelope(path,trust,historical=True,now=now)['signed']


def assert_asset(asset, path, github):
    digest,size = digest_file(path)
    if asset.get('size')!=size or asset.get('state')!='uploaded':
        raise ValueError('Existing release asset is incomplete or has a different size: '+path.name)
    if asset.get('digest'):
        if asset['digest']!='sha256:'+digest: raise ValueError('Existing release asset has different bytes: '+path.name)
    else:
        with tempfile.TemporaryDirectory(prefix='offlinewerk-asset-check-') as folder:
            checked = Path(folder)/path.name; github.download(asset,checked)
            if digest_file(checked)!=(digest,size): raise ValueError('Downloaded release asset has different bytes: '+path.name)


def _publish_verified(bundle, trust_file, *, dry_run=False, github=None, expected_signed_sha256=None):
    bundle = safe_dir(bundle)
    report = verify_bundle(bundle,trust_file)
    if expected_signed_sha256 is not None and report['catalog_sha256'] != expected_signed_sha256:
        raise ValueError('The signed candidate changed after its acceptance gate.')
    signed = decode(read_regular(bundle/'catalog.json'))['signed']
    plan = decode(read_regular(bundle/'release-plan.json'))
    commit = plan.get('source_commit','')
    if (plan.get('catalog_sha256')!=report['catalog_sha256'] or plan.get('tag')!=report['tag']
            or not re.fullmatch(r'[a-f0-9]{40}',commit)):
        raise ValueError('The publication plan differs from the signed bundle or lacks an exact Git source commit.')
    if dry_run:
        return {**report,'state':'verified-dry-run','github_writes':False,'channel_urls':[
            asset_url('updates-'+signed['channel'],'catalog-'+arch+'.json') for arch in ('amd64','arm64')]}
    github = github or GitHub(); trust = policy(trust_file); channel=signed['channel']
    lock = github.lock(channel,commit)
    try:
        pointer_tag='updates-'+channel
        pointer=github.release(pointer_tag)
        if pointer:
            # A first publication can stop immediately after creating its empty
            # draft pointer. Resume only this empty, never-public initial case.
            empty_initial = pointer.get('draft') and not github.assets(pointer) and plan.get('previous_catalog_sha256') is None
            if not empty_initial:
                old=check_remote_catalog(github.catalog(pointer),trust)
                old_hash=fingerprint(old)
                if old['channel']!=channel or (old_hash!=report['catalog_sha256'] and old_hash!=plan.get('previous_catalog_sha256')):
                    raise ValueError('Channel changed after preparation. Fetch the new baseline and prepare a newer sequence.')
                if old['sequence']>signed['sequence'] or (old['sequence']==signed['sequence'] and old_hash!=report['catalog_sha256']):
                    raise ValueError('Refusing to rewind or replace a channel sequence.')
        elif plan.get('previous_catalog_sha256') is not None:
            raise ValueError('The previously existing channel disappeared; publication stopped.')
        release=github.release(report['tag'])
        if release is None: release=github.create(report['tag'],commit)
        paths={name:bundle/name for name in report['files']}; paths['catalog.json']=bundle/'catalog.json'
        existing={asset['name']:asset for asset in github.assets(release)}
        if set(existing)-set(paths): raise ValueError('Immutable release contains unexpected assets; nothing is overwritten.')
        for name,path in paths.items():
            if name in existing: assert_asset(existing[name],path,github)
            else: github.upload(release,path)
        existing={asset['name']:asset for asset in github.assets(release)}
        if set(existing)!=set(paths): raise ValueError('Immutable release asset inventory is incomplete.')
        for name,path in paths.items(): assert_asset(existing[name],path,github)
        if release.get('draft'): github.expose(release)
        # The complete immutable release is public before any discovery alias
        # changes. Each alias is a complete signed catalog; a missing alias is
        # a retriable availability error, never a partially trusted catalog.
        if pointer is None: pointer=github.create(pointer_tag,commit,channel=True)
        with tempfile.TemporaryDirectory(prefix='offlinewerk-alias-') as folder:
            for name in ('catalog-amd64.json','catalog-arm64.json','catalog.json'):
                path=Path(folder)/name; path.write_bytes((bundle/'catalog.json').read_bytes())
                current={asset['name']:asset for asset in github.assets(pointer)}
                if name in current:
                    asset=current[name]
                    if asset.get('digest')=='sha256:'+digest_file(path)[0] and asset.get('size')==path.stat().st_size:
                        continue
                    github.delete_asset(asset)
                github.upload(pointer,path)
            final={asset['name']:asset for asset in github.assets(pointer)}
            for name in ('catalog-amd64.json','catalog-arm64.json','catalog.json'):
                if name not in final: raise ValueError('Channel publication is incomplete; retry the same bundle.')
                assert_asset(final[name],Path(folder)/name,github)
        if pointer.get('draft'): github.expose(pointer)
        return {**report,'state':'published','github_writes':True,'immutable_release':f'https://github.com/{REPOSITORY}/releases/tag/{report["tag"]}',
                'channel_urls':[asset_url(pointer_tag,'catalog-'+arch+'.json') for arch in ('amd64','arm64')]}
    finally:
        github.unlock(channel,lock)


def publish(bundle, trust_file, *, dry_run=False, github=None, expected_signed_sha256=None):
    """Freeze verified public bytes before the first network mutation.

    A source folder may be edited by a second local build; the publisher never
    mixes pre-check metadata with subsequently replaced upload payloads.
    """
    bundle=safe_dir(bundle)
    original=verify_bundle(bundle,trust_file)
    if expected_signed_sha256 is not None and original['catalog_sha256']!=expected_signed_sha256:
        raise ValueError('The signed candidate changed after its acceptance gate.')
    if dry_run:
        return _publish_verified(bundle,trust_file,dry_run=True,expected_signed_sha256=original['catalog_sha256'])
    with tempfile.TemporaryDirectory(prefix='offlinewerk-publication-snapshot-') as directory:
        snapshot=Path(directory);snapshot.chmod(0o700)
        for name in [*original['files'],'catalog.json','release-plan.json']:
            source=bundle/name
            if source.is_symlink() or not source.is_file():raise ValueError('The publication input changed before staging.')
            shutil.copyfile(source,snapshot/name)
        checked=verify_bundle(snapshot,trust_file)
        if checked['catalog_sha256']!=original['catalog_sha256']:
            raise ValueError('The publication catalog changed while staging.')
        return _publish_verified(snapshot,trust_file,github=github,expected_signed_sha256=original['catalog_sha256'])


def fetch(channel, output, trust_file, *, allow_missing=False, github=None):
    identifier(channel); output=safe_dir(output,new=True); github=github or GitHub(); trust=policy(trust_file)
    release=github.release('updates-'+channel)
    if release is None:
        if allow_missing: return {'state':'not-published','output_created':False}
        raise ValueError('The channel does not exist. Use --allow-missing only for its first release.')
    value=github.catalog(release); signed=check_remote_catalog(value,trust)
    if signed['channel']!=channel: raise ValueError('The downloaded catalog belongs to another channel.')
    required=required_files(signed); output.mkdir(parents=True)
    for name, record in required.items():
        target=output/name
        with _http_open(record['url']) as response, target.open('xb') as stream:
            size=0
            while chunk:=response.read(1024*1024):
                size+=len(chunk)
                if size>record['bytes']: raise ValueError('Download exceeds the signed byte count.')
                stream.write(chunk)
        if digest_file(target)!=(record['sha256'],record['bytes']): raise ValueError('Downloaded baseline bytes failed verification.')
    (output/'catalog.json').write_bytes(canonical(value)+b'\n')
    return verify_bundle(output,trust_file,historical=True)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    create=commands.add_parser('prepare')
    create.add_argument('--packages',type=Path); create.add_argument('--content',type=Path,action='append',default=[])
    create.add_argument('--previous',type=Path); create.add_argument('--component',action='append')
    create.add_argument('--channel',required=True); create.add_argument('--sequence',type=int,required=True)
    create.add_argument('--valid-days',type=int,default=90); create.add_argument('--revocations',type=Path)
    create.add_argument('--output',type=Path,required=True); create.add_argument('--trust',type=Path,required=True)
    for name in ('verify','publish'):
        command=commands.add_parser(name); command.add_argument('--bundle',type=Path,required=True); command.add_argument('--trust',type=Path,required=True)
        if name=='publish': command.add_argument('--dry-run',action='store_true')
    get=commands.add_parser('fetch'); get.add_argument('--channel',required=True); get.add_argument('--output',type=Path,required=True)
    get.add_argument('--trust',type=Path,required=True); get.add_argument('--allow-missing',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.action=='prepare':
            result=prepare(args.output,args.trust,channel=args.channel,sequence=args.sequence,packages=args.packages,content=args.content,
                previous=args.previous,selected=args.component,valid_days=args.valid_days,
                revocations=decode(read_regular(args.revocations.absolute())) if args.revocations else None)
        elif args.action=='verify': result=verify_bundle(args.bundle,args.trust)
        elif args.action=='publish': result=publish(args.bundle,args.trust,dry_run=args.dry_run)
        else: result=fetch(args.channel,args.output,args.trust,allow_missing=args.allow_missing)
        print(json.dumps(result,indent=2)); return 0
    except (OfflineError,OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as error:
        print('OfflineWerk component publication: '+str(error),file=sys.stderr); return 1


if __name__=='__main__': raise SystemExit(main())
