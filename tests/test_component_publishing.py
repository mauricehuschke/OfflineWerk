"""Real Ed25519/data/deb artifacts; GitHub writes stay behind a deterministic API double."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from types import SimpleNamespace

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from offlinewerk.components import canonical, decode, verify_envelope
from offlinewerk.errors import OfflineError

ROOT=Path(__file__).resolve().parents[1]


def load(name):
    spec=importlib.util.spec_from_file_location('publishing_'+name.replace('-','_'),ROOT/'scripts'/(name+'.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result


publisher=load('component-publish'); author=load('component-content'); signer=load('component-release')
workflow=load('component-publish-workflow')


class FakeGitHub:
    """Models actual asset bytes, draft visibility, lock exclusion and partial uploads."""
    def __init__(self):
        self.releases={};self.payloads={};self.next_id=1;self.events=[];self.held=False;self.fail_upload=None
    def lock(self,channel,commit):
        self.events.append(('lock',channel))
        if self.held:raise ValueError('Another publisher holds the ref lock.')
        self.held=True;return 'fixture-owned-lock'
    def unlock(self,channel,lock):
        if lock!='fixture-owned-lock':raise ValueError('Wrong lock owner.')
        self.held=False;self.events.append(('unlock',channel))
    def release(self,tag):return self.releases.get(tag)
    def create(self,tag,commit,**_):
        self.events.append(('create',tag));item={'id':self.next_id,'tag_name':tag,'target_commitish':commit,'draft':True,'assets':[]}
        self.next_id+=1;self.releases[tag]=item;return item
    def assets(self,release):return copy.deepcopy(release['assets'])
    def upload(self,release,path):
        self.events.append(('upload',release['tag_name'],path.name))
        if self.fail_upload==path.name:
            self.fail_upload=None;raise ValueError('Simulated network interruption.')
        if any(a['name']==path.name for a in release['assets']):raise ValueError('Duplicate asset')
        raw=path.read_bytes();asset={'id':self.next_id,'name':path.name,'size':len(raw),'state':'uploaded','digest':'sha256:'+hashlib.sha256(raw).hexdigest()}
        self.next_id+=1;release['assets'].append(asset);self.payloads[asset['id']]=raw
    def delete_asset(self,asset):
        self.events.append(('delete',asset['name']))
        for release in self.releases.values():release['assets'][:]=[a for a in release['assets'] if a['id']!=asset['id']]
        del self.payloads[asset['id']]
    def expose(self,release):release['draft']=False;self.events.append(('expose',release['tag_name']));return release
    def catalog(self,release):
        for name in ('catalog.json','catalog-amd64.json','catalog-arm64.json'):
            for asset in release['assets']:
                if asset['name']==name:return decode(self.payloads[asset['id']])
        raise ValueError('Missing catalog.')
    def download(self,asset,target):target.write_bytes(self.payloads[asset['id']])


class PublishingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
        self.key=Ed25519PrivateKey.generate();self.private=self.base/'test-signing-key.pem'
        self.password=b'explicit-fixture-passphrase'
        self.private.write_bytes(self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(self.password)))
        self.private.chmod(0o600)
        self.record=signer.key_record(self.key.public_key());self.public=self.base/'test-public.json';self.public.write_bytes(canonical(self.record))
        self.trust=self.base/'test-trust.json'
        self.trust.write_bytes(canonical(signer.public_policy(self.public,self.record['id'],['code','content'],['*'])))
        self.serial=0

    def content(self,ident='archive-notes',version='1.0.0',text='First editable edition'):
        self.serial+=1;directory=self.base/f'input-{self.serial}';directory.mkdir();(directory/'notes.txt').write_text(text)
        manifest=self.base/f'manifest-{self.serial}.json'
        manifest.write_bytes(canonical({'id':ident,'app_id':'files','version':version,'source':{'license':'MIT','url':'https://github.com/mauricehuschke/OfflineWerk','revision':'explicit-test-fixture'}}))
        output=self.base/f'content-{self.serial}'
        author.build(output,manifest=manifest,files=directory,revision='explicit-test-fixture')
        return output

    def bundle(self,*content,sequence=1,previous=None,packages=None,source_root=ROOT,selected=None,days=90):
        self.serial+=1;output=self.base/f'bundle-{self.serial}'
        publisher.prepare(output,self.trust,channel='test',sequence=sequence,content=content,previous=previous,
                          packages=packages,source_root=source_root,selected=selected,valid_days=days)
        signer.sign_catalog(output/'catalog.unsigned.json',self.private,self.password,output/'catalog.json')
        # A clearly synthetic source commit is only supplied for transport API
        # tests whose artifacts are never sent to any GitHub endpoint.
        plan=json.loads((output/'release-plan.json').read_text());plan['source_commit']='a'*40
        (output/'release-plan.json').write_bytes(canonical(plan))
        return output

    def test_real_content_signatures_two_architectures_and_offline_dry_run(self):
        output=self.bundle(self.content())
        checked=publisher.verify_bundle(output,self.trust)
        self.assertEqual(checked['components'],1);self.assertEqual(checked['architectures'],['amd64','arm64'])
        github=FakeGitHub();report=publisher.publish(output,self.trust,dry_run=True,github=github)
        self.assertEqual(report['state'],'verified-dry-run');self.assertEqual(github.events,[])
        self.assertTrue(report['channel_urls'][0].endswith('/updates-test/catalog-amd64.json'))

    def test_cumulative_independent_releases_keep_skipped_components_and_sources(self):
        first=self.bundle(self.content('archive-a'))
        second=self.bundle(self.content('archive-b'),previous=first,sequence=2)
        third=self.bundle(self.content('archive-a','1.1.0','New edition'),previous=second,sequence=3)
        checked=publisher.verify_bundle(third,self.trust);self.assertEqual(checked['components'],2)
        entries={item['id']:item for item in decode((third/'catalog.json').read_bytes())['signed']['components']}
        self.assertIn('/updates-test-2/',entries['archive-b']['artifact']['url'])
        self.assertIn('/updates-test-3/',entries['archive-a']['artifact']['url'])
        for entry in entries.values():self.assertTrue((third/entry['artifact']['file']).is_file())

    def test_changed_same_version_and_downgrade_and_sequence_reuse_fail(self):
        first=self.bundle(self.content(version='2.0.0'))
        for version in ('2.0.0','1.9.9'):
            with self.assertRaises(ValueError):self.bundle(self.content(version=version,text='Changed'),previous=first,sequence=2)
        with self.assertRaises(ValueError):self.bundle(self.content('another'),previous=first,sequence=1)

    def test_unchanged_content_is_retained_without_forcing_reinstall(self):
        content=self.content();first=self.bundle(content);second=self.bundle(content,previous=first,sequence=2)
        old=decode((first/'catalog.json').read_bytes())['signed']['components'][0]
        new=decode((second/'catalog.json').read_bytes())['signed']['components'][0]
        self.assertEqual(old,new)

    def test_metadata_refresh_and_version_withdrawals_keep_original_bytes(self):
        first=self.bundle(self.content('archive-a'),self.content('archive-b'))
        refreshed=self.bundle(previous=first,sequence=2)
        old=decode((first/'catalog.json').read_bytes())['signed']
        new=decode((refreshed/'catalog.json').read_bytes())['signed']
        self.assertEqual(old['components'],new['components']);self.assertGreater(new['sequence'],old['sequence'])
        withdrawn=self.base/'withdrawal'
        publisher.prepare(withdrawn,self.trust,channel='test',sequence=3,previous=refreshed,
            revocations=[{'id':'archive-a','type':'content','version':'1.0.0'}])
        signer.sign_catalog(withdrawn/'catalog.unsigned.json',self.private,self.password,withdrawn/'catalog.json')
        self.assertEqual(publisher.verify_bundle(withdrawn,self.trust)['components'],1)
        value=decode((withdrawn/'catalog.json').read_bytes())['signed']
        self.assertEqual(value['revoked'],[{'id':'archive-a','type':'content','version':'1.0.0'}])

    def test_reserved_code_ids_unknown_apps_and_unapproved_first_aid_content_are_refused(self):
        with self.assertRaises(ValueError):self.content('core')
        for app in ('unknown-app','first-aid'):
            directory=self.base/('data-'+app);directory.mkdir();(directory/'notes.txt').write_text('fixture')
            declaration=self.base/(app+'.json')
            declaration.write_bytes(canonical({'id':'archive-example','app_id':app,'version':'1.0.0',
                'source':{'license':'MIT','url':'https://github.com/mauricehuschke/OfflineWerk','revision':'test'}}))
            with self.assertRaises((ValueError,OfflineError)):
                author.build(self.base/('out-'+app),manifest=declaration,files=directory,revision='test')

    def test_tampering_source_signature_or_unlisted_private_file_blocks_publication(self):
        for mode in ('payload','signature','extra'):
            output=self.bundle(self.content())
            if mode=='payload':next(output.glob('*.zip')).write_bytes(b'tampered')
            elif mode=='signature':
                value=decode((output/'catalog.json').read_bytes());value['signed']['sequence']+=1;(output/'catalog.json').write_bytes(canonical(value))
            else:(output/'private.pem').write_bytes(b'NEVER PUBLISH')
            github=FakeGitHub()
            with self.assertRaises((ValueError,OfflineError)):publisher.publish(output,self.trust,github=github)
            self.assertEqual(github.events,[])

    def test_publish_serializes_and_exposes_immutable_bytes_before_channel(self):
        output=self.bundle(self.content());github=FakeGitHub();result=publisher.publish(output,self.trust,github=github)
        self.assertEqual(result['state'],'published');self.assertFalse(github.held)
        immutable=github.events.index(('expose','updates-test-1'))
        first_pointer=min(i for i,event in enumerate(github.events) if event[:2]==('upload','updates-test'))
        self.assertLess(immutable,first_pointer)
        pointer=github.release('updates-test');self.assertFalse(pointer['draft'])
        self.assertEqual({a['name'] for a in github.assets(pointer)},{'catalog.json','catalog-amd64.json','catalog-arm64.json'})
        for asset in github.assets(pointer):self.assertEqual(github.payloads[asset['id']],(output/'catalog.json').read_bytes())
        publisher.publish(output,self.trust,github=github)
        self.assertFalse(github.held)

    def test_upload_interruption_keeps_prior_channel_then_resumes_same_bundle(self):
        github=FakeGitHub();first=self.bundle(self.content());publisher.publish(first,self.trust,github=github)
        second=self.bundle(self.content(version='1.1.0',text='New'),previous=first,sequence=2)
        github.fail_upload=next(second.glob('*.zip')).name
        with self.assertRaises(ValueError):publisher.publish(second,self.trust,github=github)
        self.assertEqual(github.catalog(github.release('updates-test'))['signed']['sequence'],1)
        self.assertFalse(github.held)
        publisher.publish(second,self.trust,github=github)
        self.assertEqual(github.catalog(github.release('updates-test'))['signed']['sequence'],2)

    def test_alias_interruption_resumes_without_replacing_immutable_artifacts(self):
        output=self.bundle(self.content());github=FakeGitHub();github.fail_upload='catalog-arm64.json'
        with self.assertRaises(ValueError):publisher.publish(output,self.trust,github=github)
        self.assertFalse(github.release('updates-test-1')['draft'])
        publisher.publish(output,self.trust,github=github)
        self.assertFalse(github.release('updates-test')['draft'])

    def test_channel_race_and_existing_lock_are_rejected(self):
        github=FakeGitHub();first=self.bundle(self.content());publisher.publish(first,self.trust,github=github)
        second=self.bundle(self.content('archive-b'),previous=first,sequence=2)
        other=self.bundle(self.content('archive-c'),previous=first,sequence=3);publisher.publish(other,self.trust,github=github)
        with self.assertRaisesRegex(ValueError,'Channel changed'):publisher.publish(second,self.trust,github=github)
        self.assertNotIn('updates-test-2',github.releases)
        github.held=True
        with self.assertRaisesRegex(ValueError,'lock'):publisher.publish(second,self.trust,github=github)
        self.assertTrue(github.held)

    def test_publication_uses_frozen_verified_bytes_and_binds_acceptance_catalog(self):
        output=self.bundle(self.content());github=FakeGitHub()
        original_lock=github.lock
        def lock(channel,commit):
            result=original_lock(channel,commit)
            # A concurrent local build edits its output after publication starts.
            (output/'catalog.json').write_bytes(b'changed original output')
            next(output.glob('*.zip')).write_bytes(b'changed original data')
            return result
        github.lock=lock
        result=publisher.publish(output,self.trust,github=github)
        self.assertEqual(result['state'],'published')
        self.assertEqual(github.catalog(github.release('updates-test'))['signed']['sequence'],1)
        untouched=self.bundle(self.content('archive-b'));other=FakeGitHub()
        with self.assertRaisesRegex(ValueError,'acceptance gate'):
            publisher.publish(untouched,self.trust,github=other,expected_signed_sha256='0'*64)
        self.assertEqual(other.events,[])

    def test_public_policy_does_not_accept_wrong_fingerprint_private_data_or_role_expansion(self):
        with self.assertRaises(OfflineError):signer.public_policy(self.public,'0'*64,['code'],['*'])
        with self.assertRaises(OfflineError):signer.public_policy(self.public,self.record['id'],['code'],['*'],existing=self.trust)
        bad=json.loads(self.trust.read_text());bad['private_key']='never';
        with self.assertRaises(OfflineError):signer.validate_policy(bad)
        self.private.chmod(0o644)
        with self.assertRaises(OfflineError):signer.secret_file(self.private)

    def test_secret_file_signing_cli_works_and_never_accepts_unencrypted_key(self):
        content=self.content();output=self.base/'cli-bundle'
        publisher.prepare(output,self.trust,channel='test',sequence=1,content=[content])
        password=self.base/'passphrase';password.write_bytes(self.password+b'\n');password.chmod(0o600)
        run=subprocess.run([sys.executable,str(ROOT/'scripts/component-release.py'),'sign','--catalog',str(output/'catalog.unsigned.json'),
            '--private',str(self.private),'--passphrase-file',str(password),'--output',str(output/'catalog.json')],capture_output=True,text=True)
        self.assertEqual(run.returncode,0,run.stderr);self.assertNotIn(self.password.decode(),run.stdout+run.stderr)
        publisher.verify_bundle(output,self.trust)
        plain=self.base/'plain.pem';plain.write_bytes(self.key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()));plain.chmod(0o600)
        with self.assertRaises(TypeError):signer.sign_catalog(output/'catalog.unsigned.json',plain,self.password,self.base/'never.json')

    def test_original_guide_build_uses_exact_pinned_bytes_and_does_not_fake_clinical_approval(self):
        output=self.base/'guide'
        report=author.build(output,guide=ROOT/'catalogs/instructions/preparedness-basics.json',revision='explicit-test-source')
        self.assertFalse(report['clinical_approval_created']);bundle=self.bundle(output);publisher.verify_bundle(bundle,self.trust)
        pack=json.loads((ROOT/'catalogs/instructions/preparedness-basics.json').read_text());pack['summary']['en']='Changed same edition'
        path=self.base/'changed-pack.json';path.write_text(json.dumps(pack))
        with self.assertRaises(OfflineError):author.build(self.base/'invalid-guide',guide=path,revision='test')

    def test_http_errors_are_not_mistaken_for_missing_release_or_expose_token_output(self):
        def result(status,code=1):return SimpleNamespace(stdout=f'HTTP/2.0 {status} Error\ncontent-type: application/json\n\n{{"message":"error"}}',stderr='SECRET-MUST-NOT-BE-PRINTED',returncode=code)
        api=publisher.GitHub(runner=lambda *args,**kwargs:result(404))
        self.assertIsNone(api.release('updates-test'))
        api=publisher.GitHub(runner=lambda *args,**kwargs:result(401))
        with self.assertRaises(ValueError) as caught:api.release('updates-test')
        self.assertNotIn('SECRET',str(caught.exception))

    def test_workflow_inputs_are_data_and_missing_secrets_fail_before_output(self):
        env={'OFFLINEWERK_CHANNEL':'preview','OFFLINEWERK_SEQUENCE':'22','OFFLINEWERK_COMPONENTS':'media,library',
             'OFFLINEWERK_INCLUDE_GUIDES':'true','OFFLINEWERK_FIRST_RELEASE':'false','OFFLINEWERK_DRY_RUN':'true'}
        self.assertEqual(workflow.settings(env)['selected'],['media','library'])
        for field,value in [('OFFLINEWERK_COMPONENTS','media;touch /tmp/never'),('OFFLINEWERK_SEQUENCE','$(id)'),
                            ('OFFLINEWERK_CHANNEL','../stable'),('OFFLINEWERK_DRY_RUN','1')]:
            broken={**env,field:value}
            with self.assertRaises(ValueError):workflow.settings(broken)
        env['OFFLINEWERK_UPDATE_TRUST_JSON']=self.trust.read_text()
        with self.assertRaises(ValueError):workflow.run(self.base/'unused-packages',self.base/'never-output',env)
        self.assertFalse((self.base/'never-output').exists())

    def test_workflow_failed_lifecycle_cannot_publish_and_retains_correct_baseline(self):
        env={'OFFLINEWERK_CHANNEL':'preview','OFFLINEWERK_SEQUENCE':'22','OFFLINEWERK_COMPONENTS':'none',
             'OFFLINEWERK_INCLUDE_GUIDES':'true','OFFLINEWERK_FIRST_RELEASE':'true','OFFLINEWERK_DRY_RUN':'false',
             'OFFLINEWERK_UPDATE_TRUST_JSON':self.trust.read_text(),
             'OFFLINEWERK_SIGNING_KEY_PEM':self.private.read_text(),'OFFLINEWERK_SIGNING_PASSPHRASE':self.password.decode()}
        baseline=self.base/'older-packages';baseline.mkdir();(baseline/'packages.json').write_text('{}')
        seen=[]
        acceptance=SimpleNamespace(run=lambda args:seen.append(args) or 2)
        modules={'component-publish':publisher,'component-release':signer,'component-content':author,'acceptance-docker':acceptance}
        with mock.patch.object(workflow,'load',side_effect=lambda name:modules[name]), \
             mock.patch.object(publisher,'fetch',return_value={'state':'not-published'}), \
             mock.patch.object(publisher,'publish') as publish:
            with self.assertRaisesRegex(ValueError,'lifecycle acceptance did not pass'):
                workflow.run(self.base/'unused',self.base/'gated-candidate',env,baseline=baseline)
            publish.assert_not_called()
        self.assertEqual(seen[0].baseline,baseline)
        self.assertFalse(seen[0].trust.exists())

    @unittest.skipUnless(shutil.which('dpkg-deb'),'real dpkg-deb is required')
    def test_real_independent_debs_and_corresponding_sources_are_signed(self):
        from test_component_packages import ComponentPackageTests
        fixture=ComponentPackageTests('test_partial_bundle_keeps_dependencies_without_reinstalling_the_core')
        fixture.setUp();self.addCleanup(fixture.doCleanups)
        output=self.bundle(packages=fixture.packages,source_root=fixture.root)
        report=publisher.verify_bundle(output,self.trust)
        self.assertEqual(report['components'],3);self.assertEqual(len(list(output.glob('*.deb'))),3)
        self.assertEqual(len(list(output.glob('offlinewerk-source-*.tar.xz'))),1)
        archive=next(output.glob('*.tar.xz'));archive.write_bytes(archive.read_bytes()+b'changed')
        with self.assertRaises(ValueError):publisher.verify_bundle(output,self.trust)


if __name__=='__main__':unittest.main()
