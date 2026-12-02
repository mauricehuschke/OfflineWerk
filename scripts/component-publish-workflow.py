#!/usr/bin/env python3
"""Run the manual publisher workflow with validated inputs and short-lived secrets."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]


def load(name):
    spec=importlib.util.spec_from_file_location('workflow_'+name.replace('-','_'),ROOT/'scripts'/(name+'.py'))
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value


def settings(environment):
    def boolean(name):
        value=environment.get(name,'')
        if value not in ('true','false'):raise ValueError(name+' must be true or false.')
        return value=='true'
    channel=environment.get('OFFLINEWERK_CHANNEL','')
    sequence=environment.get('OFFLINEWERK_SEQUENCE','')
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,63}',channel) or not re.fullmatch(r'[1-9][0-9]{0,17}',sequence):
        raise ValueError('Choose a bounded channel and positive sequence.')
    selection=environment.get('OFFLINEWERK_COMPONENTS','')
    selected=None if selection=='all' else [] if selection=='none' else selection.split(',')
    if selected is not None and (len(selected)>256 or len(set(selected))!=len(selected)
            or any(not re.fullmatch(r'[a-z][a-z0-9-]{0,63}',part) for part in selected)):
        raise ValueError('Use all, none, or comma-separated component IDs without shell expressions or whitespace.')
    return {'channel':channel,'sequence':int(sequence),'selected':selected,
            'include_guides':boolean('OFFLINEWERK_INCLUDE_GUIDES'),
            'allow_missing':boolean('OFFLINEWERK_FIRST_RELEASE'),'dry_run':boolean('OFFLINEWERK_DRY_RUN')}


def run(packages, output, environment=None, *, baseline=None):
    env=dict(os.environ) if environment is None else environment
    values=settings(env)
    publisher,signer,author=load('component-publish'),load('component-release'),load('component-content')
    # Empty/missing settings stop before a repository write or candidate output.
    trust=signer.validate_policy(json.loads(env.get('OFFLINEWERK_UPDATE_TRUST_JSON','')))
    pem=env.get('OFFLINEWERK_SIGNING_KEY_PEM','').encode()
    password=env.get('OFFLINEWERK_SIGNING_PASSPHRASE','').encode()
    if environment is None:
        # Child git/gh processes have no reason to inherit signing material.
        os.environ.pop('OFFLINEWERK_SIGNING_KEY_PEM',None)
        os.environ.pop('OFFLINEWERK_SIGNING_PASSPHRASE',None)
    if not pem or len(password)<12:raise ValueError('Configure the encrypted publisher key and its passphrase in the protected publishing environment.')
    if baseline is None:
        raise ValueError('The publishing workflow requires an independently selected older package baseline and real Docker lifecycle acceptance.')
    with tempfile.TemporaryDirectory(prefix='offlinewerk-publisher-secrets-') as temporary:
        root=Path(temporary);root.chmod(0o700)
        private=root/'private.pem';private.write_bytes(pem);private.chmod(0o600)
        public=root/'public-trust.json';public.write_bytes(publisher.canonical(trust));public.chmod(0o600)
        # Fail before fetching large archives if the encrypted key/passphrase is
        # unusable. It is not retained in the output or written to a log.
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        key=serialization.load_pem_private_key(signer.secret_file(private),password=password)
        if not isinstance(key,Ed25519PrivateKey):raise ValueError('Only an encrypted Ed25519 publisher key is supported.')
        key_id=signer.key_record(key.public_key())['id']
        if not any(item['id']==key_id for item in trust['keys']) or key_id in trust['revoked_key_ids']:
            raise ValueError('The signing key is not enrolled in the public policy used by installed systems.')
        previous_bundle=root/'previous'
        publisher.fetch(values['channel'],previous_bundle,public,allow_missing=values['allow_missing'])
        content=[]
        if values['include_guides']:
            import subprocess
            revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
            for guide in sorted((ROOT/'catalogs/instructions').glob('*.json')):
                target=root/guide.stem
                author.build(target,guide=guide,revision=revision)
                content.append(target)
        publisher.prepare(output,public,packages=packages if values['selected']!=[] else None,content=content,
            previous=previous_bundle if previous_bundle.exists() else None,channel=values['channel'],sequence=values['sequence'],selected=values['selected'])
        signer.sign_catalog(Path(output)/'catalog.unsigned.json',private,password,Path(output)/'catalog.json')
        verified=publisher.verify_bundle(output,public)
        from types import SimpleNamespace
        acceptance=load('acceptance-docker')
        # A missing Docker engine, failed real APT upgrade, lost personal data or
        # incomplete content check blocks publication, including the dry run.
        accepted=acceptance.run(SimpleNamespace(baseline=Path(baseline),bundle=Path(output),trust=public,
            output=Path(str(output)+'-acceptance'),image='offlinewerk-acceptance:local'))
        if accepted!=0:
            raise ValueError('Actual Debian package lifecycle acceptance did not pass; no GitHub release was published.')
        evidence=Path(str(output)+'-acceptance')
        outer=publisher.decode(publisher.read_regular(evidence/'runner.json'))
        inner_raw=publisher.read_regular(evidence/'lifecycle.json')
        inner=publisher.decode(inner_raw)
        if (outer.get('status')!='passed' or inner.get('status')!='passed'
                or outer.get('lifecycle_report_sha256')!=hashlib.sha256(inner_raw).hexdigest()
                or inner.get('update_catalog_sha256')!=hashlib.sha256((Path(output)/'catalog.json').read_bytes()).hexdigest()
                or inner.get('independent_trust_sha256')!=hashlib.sha256(public.read_bytes()).hexdigest()
                or inner.get('baseline_receipt_sha256')!=hashlib.sha256((Path(baseline)/'packages.json').read_bytes()).hexdigest()):
            raise ValueError('Lifecycle evidence does not bind the exact candidate, baseline and public policy.')
        report=publisher.publish(output,public,dry_run=values['dry_run'],expected_signed_sha256=verified['catalog_sha256'])
        # Public receipt only. Never copy secrets or token-bearing process state.
        (Path(output)/'workflow-result.json').write_bytes(publisher.canonical(report)+b'\n')
        return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packages',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        print(json.dumps(run(args.packages,args.output,baseline=args.baseline),indent=2));return 0
    except Exception as error:
        # Cryptography/HTTP errors may describe configuration, but never render
        # environment values, subprocess stderr or private-key material.
        print('OfflineWerk workflow failed: '+str(error),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
