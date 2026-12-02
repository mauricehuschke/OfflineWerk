"""Real Ed25519/SQLite/file transactions; privileged package calls are intercepted."""
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest import mock
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from offlinewerk.components import ComponentUpdater, canonical, decode, verify_envelope, _secure_location, _http_url, install_code_bundle, INSTALL_HELPER
from offlinewerk.errors import OfflineError
from offlinewerk.storage import register_volume


class ComponentsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.mount = self.base/'disk'
        self.mount.mkdir()
        self.available = True
        space = mock.patch('offlinewerk.storage.shutil.disk_usage', return_value=type('Usage', (), {'total':100*1024**3, 'used':0, 'free':100*1024**3})())
        space.start()
        self.addCleanup(space.stop)
        def inspector(path):
            if not self.available:
                raise OfflineError('Missing disk', 'volume_missing')
            return {'filesystem_uuid':'test-fs', 'fstype':'ext4', 'external':True, 'writable':True}
        self.store = register_volume(self.mount, 'test-fs', inspector=inspector)
        self.key = Ed25519PrivateKey.generate()
        raw = self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        self.public = {'id':hashlib.sha256(raw).hexdigest(), 'public_key':base64.b64encode(raw).decode(), 'roles':['content','code'], 'components':['*']}
        self.trust = self.base/'trust.json'
        self.trust.write_text(json.dumps({'schema_version':1,'repository':'mauricehuschke/OfflineWerk','keys':[self.public],'revoked_key_ids':[]}))
        self.trust.chmod(0o600)
        self.host = self.base/'host.json'
        self.updater = ComponentUpdater(self.store, self.trust, self.host, arch='amd64', trust_owner=os.getuid())
        self.bundle = self.base/'bundle'
        self.bundle.mkdir()
        self.now = int(time.time())
        self.catalog = {'schema_version':1,'repository':'mauricehuschke/OfflineWerk','channel':'content-stable','sequence':1,'issued_at':self.now-10,'expires_at':self.now+3600,'components':[], 'revoked':[]}
        self.item = {'id':'preparedness','app_id':'preparedness','type':'content','content_schema':1,'version':'1.0','architectures':['all'],'base':'debian-13','core_api':[1,1],'data_layout':[2,2],'state_schema':{'read':[1,1],'write':[1,1],'after':1},'dependencies':[], 'source':{'license':'MIT','url':'https://github.com/mauricehuschke/OfflineWerk','revision':'test-fixture'}}
        self.make_payload({'pack.json':'{"title":"Fixture"}','lesson.txt':'Locally readable fixture.'})
        self.sign()

    def make_payload(self, files):
        payload = self.bundle/'pack.zip'
        with zipfile.ZipFile(payload,'w') as archive:
            for name, data in files.items():
                archive.writestr(name,data)
        self.item['artifact']={'file':'pack.zip','sha256':hashlib.sha256(payload.read_bytes()).hexdigest(),'bytes':payload.stat().st_size}
        self.catalog['components']=[self.item]

    def sign(self):
        envelope={'signed':self.catalog,'signatures':[{'key_id':self.public['id'],'signature':base64.b64encode(self.key.sign(canonical(self.catalog))).decode()}]}
        (self.bundle/'catalog.json').write_bytes(canonical(envelope))
        return envelope

    def assert_code(self, code, call):
        with self.assertRaises(OfflineError) as error:
            call()
        self.assertEqual(error.exception.code,code)

    def test_real_signature_content_activation_and_database_backup(self):
        db_path=self.store.safe_path('apps/preparedness/state/state.sqlite')
        db_path.parent.mkdir(parents=True)
        with sqlite3.connect(db_path) as db:
            db.execute('CREATE TABLE notes(value TEXT)')
            db.execute('INSERT INTO notes VALUES (?)',('preserved personal record',))
            db.execute('PRAGMA user_version=1')
        result=self.updater.apply_bundle(self.bundle)
        self.assertTrue(result['ok'])
        record=self.updater.status()['installed'][0]
        self.assertEqual((self.store.root/record['path']/'lesson.txt').read_text(),'Locally readable fixture.')
        backup=self.store.safe_path(f"recovery/components/{result['transaction']}/preparedness/state.sqlite")
        with sqlite3.connect(backup) as db:
            self.assertEqual(db.execute('SELECT value FROM notes').fetchone()[0],'preserved personal record')
        self.assertEqual(self.updater.recover()['state'],'completed')

    def test_signature_tamper_role_and_revoked_key_rejected(self):
        envelope=self.sign()
        envelope['signed']['sequence']=2
        (self.bundle/'catalog.json').write_bytes(canonical(envelope))
        self.assert_code('invalid_signature',lambda:self.updater.inspect_bundle(self.bundle))
        self.sign()
        trust=json.loads(self.trust.read_text())
        trust['keys'][0]['roles']=['code']
        self.trust.write_text(json.dumps(trust))
        self.assert_code('signer_role',lambda:self.updater.inspect_bundle(self.bundle))
        trust['keys'][0]['roles']=['content']
        trust['revoked_key_ids']=[self.public['id']]
        self.trust.write_text(json.dumps(trust))
        self.assert_code('invalid_signature',lambda:self.updater.inspect_bundle(self.bundle))

    def test_expiry_clock_architecture_schema_and_dependency_gates(self):
        original=copy.deepcopy(self.catalog)
        cases=[('catalog_expired',lambda:setattr(self.updater,'now',self.now+4000)),('clock_invalid',lambda:setattr(self.updater,'now',self.now-1000)),('component_incompatible',lambda:self.item.update(architectures=['arm64'])),('schema_incompatible',lambda:self.item.update(state_schema={'read':[2,2],'write':[2,2],'after':2})),('dependency_missing',lambda:self.item.update(dependencies=[{'id':'missing','minimum':'1'}]))]
        for code, mutate in cases:
            self.catalog=copy.deepcopy(original)
            self.item=self.catalog['components'][0]
            self.updater.now=None
            mutate(); self.sign()
            self.assert_code(code,lambda:self.updater.inspect_bundle(self.bundle))

    def test_replay_conflicting_sequence_and_downgrade(self):
        self.updater.apply_bundle(self.bundle)
        self.catalog['sequence']=2; self.item['version']='2.0'; self.sign()
        self.updater.apply_bundle(self.bundle)
        self.catalog['sequence']=1; self.item['version']='1.0'; self.sign()
        self.assert_code('catalog_replay',lambda:self.updater.inspect_bundle(self.bundle))
        self.catalog['sequence']=2; self.sign()
        self.assert_code('catalog_replay',lambda:self.updater.inspect_bundle(self.bundle))
        self.catalog['sequence']=3; self.sign()
        self.assert_code('unsafe_rollback',lambda:self.updater.inspect_bundle(self.bundle))

    def test_bad_hash_preserves_active_generation(self):
        self.updater.apply_bundle(self.bundle)
        active=self.store.safe_path('apps/preparedness/packs/preparedness/active.json').read_bytes()
        self.catalog['sequence']=2; self.item['version']='2.0'; self.sign()
        with (self.bundle/'pack.zip').open('ab') as output:
            output.write(b'corrupt')
        self.assert_code('artifact_integrity',lambda:self.updater.apply_bundle(self.bundle))
        self.assertEqual(self.store.safe_path('apps/preparedness/packs/preparedness/active.json').read_bytes(),active)

    def test_missing_disk_and_symlink_never_fall_back(self):
        self.available=False
        self.assert_code('volume_missing',lambda:self.updater.apply_bundle(self.bundle))
        self.assertFalse(self.store.safe_path('system/updates').exists())
        self.available=True
        (self.bundle/'pack.zip').rename(self.base/'real.zip')
        (self.bundle/'pack.zip').symlink_to(self.base/'real.zip')
        self.assert_code('unsafe_path',lambda:self.updater.inspect_bundle(self.bundle))

    def test_archive_traversal_and_executable_payload_rejected(self):
        for filename, code in [('../escape.txt','unsafe_archive'),('installer.py','content_executable')]:
            self.make_payload({filename:'not allowed'})
            self.sign()
            self.assert_code(code,lambda:self.updater.inspect_bundle(self.bundle))
        self.assertFalse((self.base/'escape.txt').exists())

    def test_interrupted_activation_recovers_without_rewinding_personal_data(self):
        db_path=self.store.safe_path('apps/preparedness/state/state.sqlite')
        db_path.parent.mkdir(parents=True)
        with sqlite3.connect(db_path) as db:
            db.execute('CREATE TABLE notes(value TEXT)')
            db.execute('INSERT INTO notes VALUES ("before update")')
        actual=self.updater._activate_content
        def interrupted(*args):
            result=actual(*args)
            raise OSError('simulated power interruption after pointer replacement')
        with mock.patch.object(self.updater,'_activate_content',side_effect=interrupted):
            with self.assertRaises(OSError):
                self.updater.apply_bundle(self.bundle)
        self.assertEqual(self.updater.status()['pending']['stage'],'interrupted')
        transaction=self.updater.status()['pending']['id']
        with sqlite3.connect(db_path) as db:
            db.execute('INSERT INTO notes VALUES ("new user edit after interruption")')
        self.assertTrue(self.updater.recover()['ok'])
        with sqlite3.connect(db_path) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM notes').fetchone()[0],2)
        with sqlite3.connect(self.store.safe_path(f'recovery/components/{transaction}/preparedness/state.sqlite')) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM notes').fetchone()[0],1)
        self.assertEqual(self.updater.status()['pending']['stage'],'completed')

    def test_other_update_cannot_advance_floor_while_recovery_is_pending(self):
        with mock.patch.object(self.updater,'_activate_content',side_effect=OSError('power failure')):
            with self.assertRaises(OSError): self.updater.apply_bundle(self.bundle)
        original=copy.deepcopy(self.catalog)
        self.catalog['sequence']=2; self.item['version']='2.0'; self.sign()
        self.assert_code('update_pending',lambda:self.updater.apply_bundle(self.bundle))
        self.catalog=original; self.item=self.catalog['components'][0]; self.sign()
        self.assertTrue(self.updater.recover()['ok'])

    def test_revocation_is_truthful_and_blocks_reinstall(self):
        self.updater.apply_bundle(self.bundle)
        revoked={'id':self.item['id'],'version':'1.0','type':'content'}
        self.catalog.update(sequence=2,components=[],revoked=[revoked]); self.sign()
        self.updater.apply_bundle(self.bundle)
        self.assertTrue(self.updater.status()['installed'][0]['withdrawn'])
        self.assert_code('component_revoked',lambda:self.updater.active_content('preparedness'))
        self.catalog.update(sequence=3,components=[self.item],revoked=[]); self.sign()
        self.assert_code('component_revoked',lambda:self.updater.inspect_bundle(self.bundle))

    def test_content_signer_cannot_install_code_and_fixed_elevation(self):
        payload=self.bundle/'app.deb'; payload.write_bytes(b'fake package used only before intercepted elevation')
        self.item.update(id='media',app_id='media',type='application',package='offlinewerk-app-media',artifact={'file':'app.deb','bytes':payload.stat().st_size,'sha256':hashlib.sha256(payload.read_bytes()).hexdigest()})
        self.sign()
        trust=json.loads(self.trust.read_text()); trust['keys'][0]['roles']=['content']; self.trust.write_text(json.dumps(trust))
        self.assert_code('signer_role',lambda:self.updater.inspect_bundle(self.bundle))
        trust['keys'][0]['roles']=['code']; self.trust.write_text(json.dumps(trust))
        runner=mock.Mock(return_value=subprocess.CompletedProcess([],126,'','cancelled'))
        self.updater.runner=runner
        self.assert_code('code_install_failed',lambda:self.updater.apply_bundle(self.bundle))
        self.assertEqual(runner.call_args.args[0],['/usr/bin/systemd-run','--user','--wait','--pipe','--collect','--quiet','/usr/bin/pkexec',INSTALL_HELPER,str(self.bundle)])
        self.assertFalse(self.updater.status()['installed'])

    def test_trust_defaults_empty_and_writable_trust_rejected(self):
        self.trust.chmod(0o666)
        self.assert_code('unsafe_trust',lambda:self.updater.inspect_bundle(self.bundle))
        self.trust.chmod(0o600)
        self.trust.write_text(json.dumps({'schema_version':1,'repository':'mauricehuschke/OfflineWerk','keys':[]}))
        self.assertEqual(self.updater.status()['trust'],'trust_unconfigured')

    def test_duplicate_json_and_foreign_update_transport_rejected(self):
        self.assert_code('invalid_component',lambda:decode(b'{"a":1,"a":2}'))
        for url in ['http://github.com/mauricehuschke/OfflineWerk/releases/x','https://github.com/other/project/releases/x','https://example.com/data.zip','https://user@github.com/mauricehuschke/OfflineWerk/releases/x']:
            self.assert_code('unsafe_url',lambda:_http_url(url))
        self.assertEqual(_http_url('https://github.com/mauricehuschke/OfflineWerk/releases/download/v1/catalog.json'),'https://github.com/mauricehuschke/OfflineWerk/releases/download/v1/catalog.json')

    def test_resumable_download_checks_range_length_and_final_hash(self):
        content=(self.bundle/'pack.zip').read_bytes()
        self.item['artifact']['url']='https://github.com/mauricehuschke/OfflineWerk/releases/download/v1/pack.zip'
        envelope=self.sign()
        dest=self.store.safe_path('staging/usb-bundle'); dest.mkdir(parents=True)
        (dest/'pack.zip.part').write_bytes(content[:10])
        class Response(io.BytesIO):
            status=206
            headers={'Content-Range':f'bytes 10-{len(content)-1}/{len(content)}'}
        with mock.patch('offlinewerk.components._http_open',return_value=Response(content[10:])) as request:
            result=self.updater.download_component(envelope,dest)
        self.assertEqual(request.call_args.args[1],{'Range':'bytes=10-'})
        self.assertEqual((dest/'pack.zip').read_bytes(),content)
        self.assertTrue(self.updater.inspect_bundle(result['bundle'])['ok'])

    def test_privileged_package_transaction_reverifies_staging_and_records_only_installed_version(self):
        stage=self.base/'deb-stage'
        (stage/'DEBIAN').mkdir(parents=True)
        (stage/'DEBIAN/control').write_text('Package: offlinewerk-app-media\nVersion: 1.0\nArchitecture: all\nMaintainer: OfflineWerk Test <test@example.invalid>\nDescription: isolated test package\n')
        payload=self.bundle/'app.deb'
        subprocess.run(['dpkg-deb','--root-owner-group','--build',str(stage),str(payload)],check=True,stdout=subprocess.DEVNULL)
        self.item.update(id='media',app_id='media',type='application',package='offlinewerk-app-media',artifact={'file':'app.deb','bytes':payload.stat().st_size,'sha256':hashlib.sha256(payload.read_bytes()).hexdigest()})
        self.sign()
        calls=[]
        def execute(command, **kwargs):
            calls.append(command)
            if command[0]=='/usr/bin/apt-get':
                self.assertIn('--no-download',command)
                self.assertIn('--no-remove',command)
                self.assertTrue(command[-1].startswith(str(self.base/'protected-staging')))
                self.assertEqual(hashlib.sha256(Path(command[-1]).read_bytes()).hexdigest(),self.item['artifact']['sha256'])
                return subprocess.CompletedProcess(command,0,'','')
            if command[0]=='/usr/bin/dpkg-query':
                return subprocess.CompletedProcess(command,0,'install ok installed\t1.0\tall','')
            return subprocess.run(command,**kwargs)
        original=Path.read_text
        def read_text(path,*args,**kwargs):
            if path==Path('/etc/os-release'):
                return 'ID=debian\nVERSION_ID="13"\n'
            return original(path,*args,**kwargs)
        with mock.patch('offlinewerk.components.os.getuid',return_value=0), mock.patch('offlinewerk.components._secure_location'), mock.patch.object(Path,'read_text',read_text):
            result=install_code_bundle(self.bundle,trust_store=self.trust,host_state=self.host,staging=self.base/'protected-staging',runner=execute)
            self.assertTrue(result['ok'])
            self.assertEqual(json.loads(self.host.read_text())['installed']['media']['version'],'1.0')
            self.assertTrue(any('--simulate' in c for c in calls))
            self.assertTrue(any('--yes' in c for c in calls))
            # A different signed catalog at the same sequence cannot reach APT.
            self.item['version']='2.0'; self.sign()
            self.assert_code('catalog_replay',lambda:install_code_bundle(self.bundle,trust_store=self.trust,host_state=self.host,staging=self.base/'protected-staging',runner=execute))

    def test_insufficient_space_and_incompatible_schema_leave_existing_state(self):
        self.updater.apply_bundle(self.bundle)
        original=self.updater.status()['installed'][0]['version']
        self.catalog['sequence']=2; self.item['version']='2.0'; self.sign()
        with mock.patch.object(self.store,'ensure_space',side_effect=OfflineError('Full disk','insufficient_space')):
            self.assert_code('insufficient_space',lambda:self.updater.apply_bundle(self.bundle))
        self.assertEqual(self.updater.status()['installed'][0]['version'],original)

    def test_expired_pending_can_be_cancelled_without_data_rewind(self):
        actual=self.updater._activate_content
        def interrupted(*args):
            actual(*args)
            raise OSError('interrupted after activation')
        with mock.patch.object(self.updater,'_activate_content',side_effect=interrupted):
            with self.assertRaises(OSError): self.updater.apply_bundle(self.bundle)
        transaction=self.updater.status()['pending']['id']
        self.updater.now=self.now+5000
        self.assert_code('catalog_expired',self.updater.recover)
        self.assert_code('update_changed',lambda:self.updater.cancel_pending('wrong-transaction'))
        self.assertTrue(self.updater.cancel_pending(transaction)['preserved_applied_changes'])
        self.assertEqual(self.updater.active_content('preparedness')['version'],'1.0')
        self.assertEqual(self.updater.recover()['state'],'cancelled')

    def test_privileged_helper_requires_actual_administrator(self):
        with mock.patch('offlinewerk.components.os.getuid',return_value=1000):
            self.assert_code('authorization_required',lambda:install_code_bundle(self.bundle))


if __name__=='__main__':
    unittest.main()
