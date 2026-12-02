"""Real Ed25519, HDD files, SQLite and HTTP; GitHub transport is controlled."""
import base64
import copy
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import time
import unittest
from unittest import mock
import zipfile

import test_components
from offlinewerk.components import (ComponentUpdater, canonical, decode, process_started_at,
                                    restart_needed, verify_envelope, _selected_components,
                                    protected_update_jobs, _secure_location)
from offlinewerk.errors import OfflineError
from offlinewerk.manager import Manager
from offlinewerk.platform import AppPlatform, AppState
from offlinewerk.server import LocalServer, session_token
from offlinewerk.update_channel import UpdateChannel


class Response(io.BytesIO):
    status = 200
    headers = {}


class UpdateChannelTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_components.ComponentsTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.f = self.fixture
        self.f.catalog['channel'] = 'stable'
        self.f.item['artifact']['url'] = 'https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable-1/pack.zip'
        self.f.sign()
        self.tick = self.f.now
        self.channel = UpdateChannel(self.f.updater, clock=lambda:self.tick)
        self.requests = []
        self.transport = mock.patch('offlinewerk.components._http_open', side_effect=self.open)
        self.transport.start()
        self.addCleanup(self.transport.stop)

    def open(self, url, headers=None):
        self.requests.append((url, headers))
        if url.endswith('catalog-amd64.json') or url.endswith('catalog-arm64.json'):
            return Response((self.f.bundle/'catalog.json').read_bytes())
        name = url.rsplit('/',1)[1]
        return Response((self.f.bundle/name).read_bytes())

    def check_code(self, code, function):
        with self.assertRaises(OfflineError) as error:
            function()
        self.assertEqual(error.exception.code, code)

    def add_code(self, version='1.0'):
        item = copy.deepcopy(self.f.item)
        payload = self.f.bundle/'app.deb'
        payload.write_bytes(b'Not installed: only a signed transport fixture')
        item.update(id='media', app_id='media', type='application', package='offlinewerk-app-media', version=version)
        item['artifact'] = {'file':payload.name,'bytes':payload.stat().st_size,'sha256':hashlib.sha256(payload.read_bytes()).hexdigest(),
                            'url':'https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable-1/app.deb'}
        self.f.catalog['components'].append(item)
        self.f.sign()
        return item

    def test_defaults_are_fixed_architecture_alias_and_check_only(self):
        before = sorted(self.f.store.root.rglob('*'))
        status = self.channel.status()
        self.assertEqual(status['policy'], {'schema_version':1,'channel':'stable','mode':'check','interval_hours':24})
        self.assertTrue(status['catalog_url'].endswith('/updates-stable/catalog-amd64.json'))
        self.assertFalse(status['automatic_code_install'])
        self.assertEqual(sorted(self.f.store.root.rglob('*')), before)
        self.f.updater.arch='arm64'
        self.assertTrue(self.channel.url().endswith('/catalog-arm64.json'))

    def test_invalid_policy_never_changes_existing_settings(self):
        original=self.channel.policy()
        for fields in ({'channel':'evil','mode':'check','interval_hours':24},
                       {'channel':'stable','mode':'install-everything','interval_hours':24},
                       {'channel':'stable','mode':'check','interval_hours':False},
                       {'channel':'stable','mode':'check','interval_hours':0},
                       {'channel':'stable','mode':'check','interval_hours':24,'url':'https://evil.invalid'}):
            self.check_code('invalid_request',lambda:self.channel.configure(fields))
            self.assertEqual(self.channel.policy(),original)

    def test_check_persists_verified_metadata_without_downloading_payload(self):
        result=self.channel.check()
        self.assertEqual([i['id'] for i in result['components']],['preparedness'])
        self.assertEqual(len(self.requests),1)
        self.assertFalse(self.f.store.safe_path('apps/preparedness/packs').exists())
        self.assertEqual(self.f.updater._local_state()['catalogs']['stable']['sequence'],1)
        reloaded=UpdateChannel(self.f.updater,clock=lambda:self.tick)
        self.assertEqual(reloaded.status()['state']['catalog_sha256'],result['catalog_sha256'])
        self.assertEqual(reloaded.reconcile()['waiting'],'not_due')
        self.assertEqual(len(self.requests),1)

    def test_metadata_check_advances_replay_floor_before_payload_activation(self):
        self.f.catalog['sequence']=3; self.f.sign(); self.channel.check()
        self.f.catalog['sequence']=2; self.f.sign()
        self.check_code('catalog_replay',self.channel.check)
        self.assertFalse(self.f.updater.status()['installed'])

    def test_cumulative_catalog_downloads_only_new_versions_and_preserves_envelope(self):
        self.f.updater.apply_bundle(self.f.bundle)
        extra=copy.deepcopy(self.f.item); extra.update(id='repair-pack',app_id='repair')
        payload=self.f.bundle/'repair.zip'
        with zipfile.ZipFile(payload,'w') as archive: archive.writestr('lesson.txt','second content fixture')
        extra['artifact']={'file':payload.name,'bytes':payload.stat().st_size,'sha256':hashlib.sha256(payload.read_bytes()).hexdigest(),
                           'url':'https://github.com/mauricehuschke/OfflineWerk/releases/download/updates-stable-2/repair.zip'}
        self.f.catalog['sequence']=2; self.f.catalog['components'].append(extra); original=self.f.sign()
        self.channel.check(); result=self.channel.install()
        self.assertEqual(result['installed'],['repair-pack'])
        self.assertEqual([Path(url).name for url,_ in self.requests],['catalog-amd64.json','repair.zip'])
        downloaded=self.f.store.safe_path('system/updates/transaction.json')
        transaction=json.loads(downloaded.read_text())
        self.assertEqual(decode((Path(transaction['bundle'])/'catalog.json').read_bytes()),original)
        self.assertEqual(self.f.updater.active_content('preparedness')['version'],'1.0')
        self.assertEqual(self.f.updater.active_content('repair-pack')['version'],'1.0')

    def test_same_version_different_signed_bytes_is_rejected(self):
        self.f.updater.apply_bundle(self.f.bundle)
        self.f.make_payload({'lesson.txt':'different same-version bytes'})
        self.f.catalog['sequence']=2; self.f.sign()
        self.check_code('version_conflict',self.channel.check)

    def test_newer_installed_version_is_never_downgraded_by_a_channel(self):
        self.f.item['version']='3.0'; self.f.sign(); self.f.updater.apply_bundle(self.f.bundle)
        self.f.catalog['sequence']=2; self.f.item['version']='2.0'; self.f.sign()
        self.assertFalse(self.channel.check()['components'])
        self.assertFalse(self.channel.install()['selection'])
        self.assertEqual(self.f.updater.active_content('preparedness')['version'],'3.0')

    def test_automatic_content_never_runs_pkexec_for_code_or_code_revocations(self):
        self.add_code()
        self.f.catalog['revoked']=[{'id':'old-app','type':'application','version':'0.1'}]
        self.f.sign()
        self.f.updater.runner=mock.Mock(side_effect=AssertionError('No automatic privilege request'))
        self.channel.configure({'channel':'stable','mode':'auto-content','interval_hours':24})
        result=self.channel.reconcile()
        self.assertEqual(result['installed'],['preparedness'])
        self.f.updater.runner.assert_not_called()
        self.assertEqual([Path(url).name for url,_ in self.requests],['catalog-amd64.json','pack.zip'])
        self.assertEqual(self.channel.status()['state']['available'][0]['id'],'media')
        self.assertIn(self.f.catalog['revoked'][0], self.f.updater._local_state()['revoked'])

    def test_download_mode_stages_code_without_requesting_administrator(self):
        self.add_code()
        self.f.updater.runner=mock.Mock(side_effect=AssertionError('No automatic installation'))
        self.channel.configure({'channel':'stable','mode':'download','interval_hours':24})
        result=self.channel.reconcile()
        self.assertEqual(set(result['selection']),{'preparedness','media'})
        self.assertTrue((Path(result['bundle'])/'app.deb').is_file())
        self.f.updater.runner.assert_not_called()
        self.assertFalse(self.f.updater.status()['installed'])

    def test_failed_network_uses_bounded_persistent_retry_and_preserves_content(self):
        self.f.updater.apply_bundle(self.f.bundle)
        with mock.patch('offlinewerk.components._http_open',side_effect=OfflineError('Offline','download_failed')) as network:
            self.check_code('download_failed',self.channel.reconcile)
            self.assertEqual(self.channel.status()['state']['next_check_at'],self.tick+300)
            self.assertEqual(self.channel.reconcile()['waiting'],'not_due')
            self.assertEqual(network.call_count,1)
            self.tick+=301
            self.check_code('download_failed',self.channel.reconcile)
            self.assertEqual(self.channel.status()['state']['next_check_at'],self.tick+600)
        self.assertEqual(self.f.updater.active_content('preparedness')['version'],'1.0')

    def test_missing_drive_makes_no_host_fallback_or_network_request(self):
        self.f.available=False
        self.check_code('volume_missing',self.channel.reconcile)
        self.assertFalse(self.requests)
        self.assertFalse(self.f.store.safe_path('system/updates/policy.json').exists())

    def test_unknown_dependency_is_visible_and_not_downloaded(self):
        self.f.item['dependencies']=[{'id':'uninstalled-engine','minimum':'1'}]; self.f.sign()
        result=self.channel.check()
        self.assertFalse(result['components'])
        self.assertEqual(result['blocked'][0]['reason'],'dependency_missing')
        self.assertFalse(self.channel.download()['selection'])
        self.assertEqual(len(self.requests),1)

    def test_changed_cached_catalog_is_rejected_before_download(self):
        self.channel.check()
        self.f.catalog['sequence']=2
        self.f.store.atomic_json(self.f.store.safe_path('system/updates/channel-catalog.json'),self.f.sign())
        self.check_code('update_changed',self.channel.download)
        self.assertEqual(len(self.requests),1)

    def test_interrupted_automatic_content_waits_for_explicit_recovery(self):
        self.channel.configure({'channel':'stable','mode':'auto-content','interval_hours':24})
        original=self.f.updater._activate_content
        def fail_after_activation(*args):
            original(*args)
            raise OSError('simulated interruption after pointer switch')
        with mock.patch.object(self.f.updater,'_activate_content',side_effect=fail_after_activation):
            with self.assertRaises(OSError): self.channel.reconcile()
        self.tick+=86401
        self.assertEqual(self.channel.reconcile()['waiting'],'update_pending')
        self.assertTrue(self.f.updater.recover()['ok'])
        self.assertEqual(self.f.updater.active_content('preparedness')['version'],'1.0')

    def test_invalid_selection_does_not_invent_unsigned_components(self):
        for selection in (['not-signed'],['preparedness','preparedness'],'preparedness',[{}]):
            self.check_code('invalid_selection',lambda:_selected_components(self.f.catalog,selection))

    def test_packaged_index_migration_preserves_records_and_is_idempotent(self):
        AppPlatform(self.f.store).migrate()
        app=AppState(self.f.store,'media')
        saved=app.put_record('note','personal',{'title':'Do not lose this','extra_future_field':{'kept':True}})
        item=self.add_code()
        item['migration']='app-state-index-v1'
        with self.f.store.lock():
            backups=self.f.updater._backup('media','migration-fixture')
            self.f.updater._migrate(item)
            self.f.updater._migrate(item)
        self.assertEqual(app.list_records('note')[0],saved)
        path=self.f.store.safe_path('apps/media/state/state.sqlite')
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='records_kind_updated'").fetchone()[0],1)
        with sqlite3.connect(self.f.store.safe_path(backups[0]['path'])) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM records').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='records_kind_updated'").fetchone()[0],0)

    def test_unsupported_migrations_and_content_sql_are_refused(self):
        self.f.item['migration']='arbitrary-sql'; self.f.sign()
        self.check_code('migration_unsupported',self.channel.check)
        self.f.item['migration']='app-state-index-v1'; self.f.sign()
        self.check_code('migration_unsupported',self.channel.check)

    def test_interrupted_packaged_migration_rolls_back_before_safe_retry(self):
        AppPlatform(self.f.store).migrate()
        app=AppState(self.f.store,'media')
        saved=app.put_record('note','survives',{'text':'retained before and after a failed migration'})
        item=self.add_code(); item['migration']='app-state-index-v1'
        from offlinewerk.platform import _connect
        def interrupted_connection(*args,**kwargs):
            connection=_connect(*args,**kwargs)
            class Wrapper:
                def execute(self,sql,*params):
                    if sql=='COMMIT':
                        raise OSError('simulated interruption at commit boundary')
                    return connection.execute(sql,*params)
                def close(self): connection.close()
            return Wrapper()
        with self.f.store.lock(), mock.patch('offlinewerk.platform._connect',side_effect=interrupted_connection):
            with self.assertRaises(OSError): self.f.updater._migrate(item)
        path=self.f.store.safe_path('apps/media/state/state.sqlite')
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='records_kind_updated'").fetchone()[0],0)
        self.assertEqual(app.list_records('note')[0],saved)
        with self.f.store.lock(): self.f.updater._migrate(item)
        self.assertEqual(app.list_records('note')[0],saved)

    def test_restart_requirement_is_bound_to_process_birth_not_a_writable_ack(self):
        self.assertGreater(process_started_at(),0)
        with mock.patch('offlinewerk.components.process_started_at',return_value=100):
            self.assertTrue(restart_needed({'restart_required':True,'installed_at':101}))
            self.assertFalse(restart_needed({'restart_required':True,'installed_at':99}))
            self.assertTrue(restart_needed({'restart_required':True}))


class UpdateHTTPAndRestartTests(unittest.TestCase):
    def setUp(self):
        self.fixture=UpdateChannelTests('runTest'); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        self.f=self.fixture.f
        self.manager=Manager(storage_factory=lambda:self.f.store)
        self.server=LocalServer(0,self.manager,'signed-channel-ui-session')
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        def close():
            self.server.shutdown(); self.server.server_close(); self.thread.join(3)
        self.addCleanup(close)
        patcher=mock.patch('offlinewerk.updates_http.ComponentUpdater',return_value=self.f.updater)
        patcher.start(); self.addCleanup(patcher.stop)

    def request(self,path,body=None,token=True):
        client=http.client.HTTPConnection('127.0.0.1',self.server.server_address[1],timeout=5)
        headers={'X-Offlinewerk-Token':self.server.token} if token else {}
        if body is not None: headers['Content-Type']='application/json'
        client.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),headers)
        response=client.getresponse(); payload=response.read(); client.close()
        return response.status,json.loads(payload) if response.getheader('Content-Type','').startswith('application/json') else payload

    def wait(self):
        for _ in range(150):
            with self.manager._guard: value=copy.deepcopy(self.manager._job)
            if not value['running']: return value
            time.sleep(.02)
        self.fail('Background operation did not finish')

    def test_ui_can_check_download_and_install_content_without_path_or_url(self):
        self.assertEqual(self.request('/api/components/policy',token=False)[0],403)
        self.assertEqual(self.request('/api/components/policy')[1]['policy']['mode'],'check')
        self.assertEqual(self.request('/api/components/policy',{'channel':'stable','mode':'check','interval_hours':12})[0],200)
        for action in ('check','download','install-latest'):
            self.assertEqual(self.request('/api/components/'+action,{})[0],202)
            result=self.wait(); self.assertIsNone(result['error'],result)
        self.assertEqual(self.f.updater.active_content('preparedness')['version'],'1.0')
        self.assertEqual(self.request('/api/components/policy')[1]['state']['phase'],'current')

    def test_maintenance_blocks_other_app_routes_and_restart_is_fixed(self):
        self.manager.begin_code_update()
        self.assertEqual(self.request('/api/apps')[0],409)
        self.assertEqual(self.request('/api/components/check',{})[0],409)
        self.assertEqual(self.request('/api/status')[0],200)
        self.assertEqual(self.request('/api/components/restart',{},token=False)[0],403)
        self.assertIn(b'/maintenance.js',self.request('/')[1])
        with mock.patch('offlinewerk.manager.subprocess.run',return_value=subprocess.CompletedProcess([],0,'','')) as runner:
            self.assertEqual(self.request('/api/components/restart',{'command':'evil'})[0],400)
            self.assertEqual(self.request('/api/components/restart',{})[0],202)
            self.assertEqual(runner.call_args.args[0],['/usr/bin/systemd-run','--user','--collect','--quiet','--on-active=2s','/usr/bin/systemctl','--user','restart','offlinewerk-manager.service'])

    def test_ui_code_install_binds_selection_and_enters_restart_screen(self):
        item=self.fixture.add_code()
        calls=[]
        def installer(command,**kwargs):
            calls.append(command)
            self.assertEqual(command[-4], '--catalog-sha256')
            self.assertEqual(command[-2], '--components')
            self.assertEqual(command[-1], 'preparedness,media')
            self.f.host.write_text(json.dumps({'schema_version':1,'catalogs':{},'revoked':[],
                'installed':{'media':{**item,'artifact_sha256':item['artifact']['sha256'],
                                     'installed_at':time.time(),'restart_required':True}}}))
            return subprocess.CompletedProcess(command,0,'','')
        self.f.updater.runner=installer
        self.assertEqual(self.request('/api/components/check',{})[0],202); self.assertIsNone(self.wait()['error'])
        self.assertEqual(self.request('/api/components/install-latest',{})[0],202)
        result=self.wait(); self.assertIsNone(result['error'],result)
        self.assertTrue(result['result']['restart_required'])
        self.assertEqual(len(calls),1)
        self.assertTrue(self.request('/api/status')[1]['restart_required'])
        self.assertEqual(self.request('/api/apps')[0],409)
        self.assertIn(b'/maintenance.js',self.request('/')[1])

    def test_same_boot_runtime_token_survives_restart_and_unsafe_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as runtime, mock.patch.dict(os.environ,{'XDG_RUNTIME_DIR':runtime}):
            token=session_token()
            self.assertEqual(session_token(),token)
            path=Path(runtime)/'offlinewerk'/'ui-token'
            path.chmod(0o644)
            with self.assertRaises(OfflineError) as error: session_token()
            self.assertEqual(error.exception.code,'runtime_permissions')
            path.chmod(0o600)
            (path.parent/'ui-token-boot').write_text('different-boot')
            self.assertNotEqual(session_token(),token)

    def test_code_activation_waits_for_inflight_requests_before_replacing_modules(self):
        entered=threading.Event(); release=threading.Event(); drained=threading.Event()
        def request():
            with self.manager.request_scope():
                entered.set(); release.wait(5)
        def activate():
            self.manager.begin_code_update(); drained.set()
        existing=threading.Thread(target=request); existing.start(); self.assertTrue(entered.wait(2))
        updater=threading.Thread(target=activate); updater.start()
        try:
            for _ in range(100):
                if self.manager._maintenance: break
                time.sleep(.01)
            self.assertTrue(self.manager._maintenance)
            self.assertFalse(drained.is_set())
            self.assertEqual(self.request('/api/apps')[0],409)
            release.set(); self.assertTrue(drained.wait(2))
        finally:
            release.set(); existing.join(2); updater.join(2)

    def test_new_login_blocks_apps_and_restart_until_root_worker_has_finished(self):
        running={'blocked':True,'running':True,'recovery':[],
                 'jobs':[{'kind':'components','state':'running','action':None}]}
        empty={'blocked':False,'running':False,'recovery':[],'jobs':[]}
        with mock.patch('offlinewerk.manager.protected_update_jobs',return_value=running) as workers:
            storage=mock.Mock(side_effect=AssertionError('No app/storage load during package replacement'))
            self.manager=Manager(storage_factory=storage); self.server.manager=self.manager
            self.assertTrue(self.manager._maintenance)
            self.assertEqual(self.request('/api/apps')[0],409)
            self.assertEqual(self.request('/api/components/restart',{})[0],409)
            self.assertEqual(self.request('/api/components/recover',{})[0],409)
            status=self.request('/api/status')[1]
            self.assertTrue(status['job']['running']); self.assertFalse(status['restart_allowed'])
            with self.assertRaises(OfflineError) as busy:
                self.manager.start_action('component-recover',lambda:None)
            self.assertEqual(busy.exception.code,'busy')
            workers.return_value=empty
            self.assertTrue(self.request('/api/status')[1]['restart_allowed'])
            self.assertTrue(self.manager._maintenance)
            with mock.patch('offlinewerk.manager.subprocess.run',return_value=subprocess.CompletedProcess([],0,'','')):
                self.assertEqual(self.request('/api/components/restart',{})[0],202)
            self.assertFalse(Manager(storage_factory=storage)._maintenance)

    def test_new_login_exposes_interrupted_native_recovery_without_restart_escape(self):
        interrupted={'blocked':True,'running':False,'recovery':['native'],
                     'jobs':[{'kind':'native','state':'interrupted','action':'apply-system'}]}
        with mock.patch('offlinewerk.manager.protected_update_jobs',return_value=interrupted):
            self.manager=Manager(storage_factory=lambda:self.f.store); self.server.manager=self.manager
            status=self.request('/api/status')[1]
            self.assertEqual(status['protected_updates']['recovery'],['native'])
            self.assertFalse(status['job']['running']); self.assertFalse(status['restart_allowed'])
            self.assertEqual(self.request('/api/apps')[0],409)
            self.assertEqual(self.request('/api/components/restart',{})[0],409)
            self.manager.component_request_allowed('/api/native-updates/check')
            with self.assertRaises(OfflineError): self.manager.component_request_allowed('/api/native-updates/apply-system')
            self.assertIn(b'id="recover-native"',self.request('/')[1])


class ProtectedWorkerReportTests(unittest.TestCase):
    def test_fixed_unit_and_receipt_detect_running_interruption_completion_and_unsafe_state(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'transaction.json'; path.write_text(json.dumps({'schema_version':1,'stage':'installing'})); path.chmod(0o600)
            reports=(('components','offlinewerk-component-install.service',path),)
            # Use the test account's protected fixture, without changing the
            # production root-owner rule or accepting any path from a request.
            with mock.patch('offlinewerk.components.WORKER_REPORTS',reports), mock.patch('offlinewerk.components._secure_location',side_effect=lambda p:_secure_location(p,owner=os.getuid())):
                runner=mock.Mock(return_value=subprocess.CompletedProcess([],0,'active\n',''))
                self.assertTrue(protected_update_jobs(runner=runner)['running'])
                self.assertEqual(runner.call_args.args[0],['/usr/bin/systemctl','--system','show','--property=ActiveState','--value','offlinewerk-component-install.service'])
                runner.return_value=subprocess.CompletedProcess([],0,'inactive\n','')
                status=protected_update_jobs(runner=runner)
                self.assertFalse(status['running']); self.assertEqual(status['recovery'],['components'])
                runner.side_effect=OSError('system bus unavailable')
                self.assertEqual(protected_update_jobs(runner=runner)['jobs'][0]['state'],'unknown')
                runner.side_effect=None
                path.write_text(json.dumps({'schema_version':1,'stage':'completed'}))
                self.assertFalse(protected_update_jobs(runner=runner)['blocked'])
                path.write_text(json.dumps({'schema_version':1,'stage':['invalid']}))
                self.assertEqual(protected_update_jobs(runner=runner)['jobs'][0]['state'],'unavailable')
                path.chmod(0o666)
                self.assertEqual(protected_update_jobs(runner=runner)['jobs'][0]['state'],'unavailable')


if __name__=='__main__':
    unittest.main()
