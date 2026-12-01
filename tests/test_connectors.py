"""Real local rclone transfers plus provider and failure boundary fixtures.

No Google/Microsoft/NAS account is accessed by these tests.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

from test_storage import VolumeFixture
from offlinewerk.connectors import ConnectorManager, RcloneRunner, PROVIDERS, relative_path
from offlinewerk.errors import OfflineError
from offlinewerk.jobs import JobQueue
from offlinewerk.platform import AppPlatform
from offlinewerk.vault import CredentialVault, VAULT_PATH
from offlinewerk.cloud_setup import configure as configure_assistant

PASSWORD='a long cloud fixture passphrase'
LOCAL={'local':{'id':'local','backend':'local','config_keys':['type'],'endpoint_policy':'fixture','supports_native_exports':False}}


class ConnectorFixture(VolumeFixture):
    def setUp(self):
        super().setUp()
        patcher=mock.patch('offlinewerk.storage.shutil.disk_usage',return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3))
        patcher.start(); self.addCleanup(patcher.stop)
        AppPlatform(self.storage).migrate()
        runtime=self.base/'runtime'; runtime.mkdir(mode=0o700)
        self.vault=CredentialVault(self.storage,runtime_root=lambda:runtime)
        self.vault.create(PASSWORD)
        self.manager=ConnectorManager(self.storage,self.vault,providers={**PROVIDERS,**LOCAL})
        self.source=self.base/'source'; self.source.mkdir()

    def local(self):
        self.manager.save_connection({'id':'nas','provider':'local','label':'Test source','remote':'source:'+str(self.source),'enabled':True,'on_login':True})
        self.manager.import_config('nas','[source]\ntype=local\n')
        return self.storage.safe_path('apps/cloud/instances/nas/files/originals')

    def run_job(self, connection='nas'):
        job=self.manager.enqueue(connection)
        self.manager.run_pending()
        return self.manager.jobs.get(job['id'])


@unittest.skipUnless(shutil.which('rclone'),'Debian rclone is required for end-to-end local backend tests')
class LocalRcloneTests(ConnectorFixture):
    def test_first_incremental_history_tombstones_and_private_credentials(self):
        dest=self.local()
        (self.source/'notes.txt').write_text('first version')
        (self.source/'removed.txt').write_text('retain after source deletion')
        job=self.run_job()
        self.assertEqual(job['state'],'verified',job)
        self.assertEqual((dest/'notes.txt').read_text(),'first version')
        self.assertEqual(job['result']['copied'],2)
        second=self.run_job()
        self.assertEqual(second['result']['unchanged'],2)
        (self.source/'notes.txt').write_text('changed remote bytes')
        (self.source/'removed.txt').unlink()
        (self.source/'new.txt').write_text('new file')
        third=self.run_job()
        self.assertEqual(third['state'],'verified',third)
        self.assertEqual(third['result']['deleted_remotely'],1)
        self.assertEqual((dest/'removed.txt').read_text(),'retain after source deletion')
        history=self.storage.safe_path('apps/cloud/instances/nas/versions/history')
        self.assertEqual([p.read_text() for p in history.rglob('notes.txt')],['first version'])
        self.assertEqual((dest/'notes.txt').read_text(),'changed remote bytes')
        self.assertEqual(self.manager.connections()[0]['objects'],2)
        self.assertNotIn(b'[source]',self.storage.safe_path(VAULT_PATH).read_bytes())
        self.assertEqual(list((self.base/'runtime').iterdir()),[])

    def test_local_edit_conflict_accept_remote_is_journaled_and_recoverable(self):
        dest=self.local(); (self.source/'notes.txt').write_text('old remote')
        self.assertEqual(self.run_job()['state'],'verified')
        (dest/'notes.txt').write_text('my local edit')
        (self.source/'notes.txt').write_text('new remote')
        job=self.run_job()
        self.assertEqual(job['state'],'incomplete')
        self.assertEqual((dest/'notes.txt').read_text(),'my local edit')
        conflict=self.manager.conflicts('nas')[0]
        remote=self.storage.safe_path(conflict['remote_copy'])
        self.assertEqual(remote.read_text(),'new remote')
        def power_loss(stage):
            if stage=='previous-preserved': raise OSError('simulated power interruption')
        with mock.patch.object(self.manager,'_checkpoint',side_effect=power_loss):
            with self.assertRaises(OSError): self.manager.resolve_conflict('nas',conflict['id'],'accept-remote')
        self.assertEqual(remote.read_text(),'new remote')
        self.manager._recover_transfers('nas')
        self.assertEqual((dest/'notes.txt').read_text(),'new remote')
        self.assertEqual(self.manager.conflicts('nas'),[])
        versions=self.storage.safe_path('apps/cloud/instances/nas/versions/local-edits')
        self.assertEqual([p.read_text() for p in versions.rglob('notes.txt')],['my local edit'])
        self.assertEqual(self.run_job()['state'],'verified')

    def test_keep_local_remains_explicitly_incomplete_and_remote_copy_survives(self):
        dest=self.local(); (self.source/'notes.txt').write_text('remote')
        self.run_job(); (dest/'notes.txt').write_text('my edit')
        self.assertEqual(self.run_job()['state'],'incomplete')
        conflict=self.manager.conflicts('nas')[0]
        self.manager.resolve_conflict('nas',conflict['id'],'keep-local')
        self.assertEqual((dest/'notes.txt').read_text(),'my edit')
        self.assertEqual(self.storage.safe_path(conflict['remote_copy']).read_text(),'remote')
        repeated=self.run_job()
        self.assertEqual(repeated['state'],'incomplete')
        self.assertEqual(repeated['result']['local_override'],1)
        (self.source/'notes.txt').write_text('a later remote revision')
        changed=self.run_job()
        self.assertEqual(changed['result']['conflict'],1)
        self.assertEqual((dest/'notes.txt').read_text(),'my edit')

    def test_verified_commit_after_rename_recovers_without_second_remote_download(self):
        dest=self.local(); (self.source/'item').write_text('kept')
        def power_loss(stage):
            if stage=='destination-replaced': raise OSError('simulated interruption')
        with mock.patch.object(self.manager,'_checkpoint',side_effect=power_loss):
            failed=self.run_job()
        self.assertEqual(failed['state'],'failed')
        self.assertEqual((dest/'item').read_text(),'kept')
        self.manager._recover_transfers('nas')
        with self.manager._db('nas') as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM transfers').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM objects').fetchone()[0],1)
        with mock.patch.object(self.manager.runner,'run',wraps=self.manager.runner.run) as runner:
            job=self.run_job()
        self.assertEqual(job['state'],'verified')
        self.assertTrue(all(call.args[0][0]=='lsjson' for call in runner.call_args_list))

    def test_failed_inventory_never_tombstones_and_last_verified_is_preserved(self):
        dest=self.local(); (self.source/'notes').write_text('preserved')
        self.run_job()
        previous=self.manager.connections()[0]['last_verified_at']
        with mock.patch.object(self.manager.runner,'run',side_effect=OfflineError('redacted','source_offline')):
            job=self.run_job()
        self.assertEqual(job['state'],'offline')
        connection=self.manager.connections()[0]
        self.assertEqual(connection['status'],'offline')
        self.assertEqual(connection['last_verified_at'],previous)
        self.assertEqual(connection['objects'],1)
        self.assertEqual((dest/'notes').read_text(),'preserved')


class ConnectorBoundaries(ConnectorFixture):
    def test_headless_assistant_forces_no_browser_and_never_puts_token_in_argv(self):
        config=self.base/'setup-config'; config.write_text('[safe]\ntype=drive\nscope=drive.readonly\n')
        steps=[{'State':'is-local','Option':{'Name':'config_is_local','Default':True}},
               {'State':'manual-token','Option':{'Name':'config_token','IsPassword':False,'Help':'Authorize on your other trusted computer.'}},
               {'State':''}]
        calls=[]; hidden=[]
        def process(command,**kwargs):
            calls.append((command,kwargs['env']))
            if len(calls)==3:
                config.write_text('[safe]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"secret-answer"}\n')
            return SimpleNamespace(returncode=0,stdout=json.dumps(steps[len(calls)-1]).encode())
        def password(label): hidden.append(label); return 'secret-answer'
        result=configure_assistant(config,'safe','drive',self.base,password=password,prompt=lambda _:self.fail('OAuth token must be hidden'),write=lambda _:None,run=process)
        self.assertEqual(result['authorization'],'manual-headless')
        self.assertEqual(calls[1][1]['RCLONE_RESULT'],'false')
        self.assertEqual(calls[2][1]['RCLONE_RESULT'],'secret-answer')
        for command,_ in calls:
            self.assertEqual(command[0],'/usr/bin/rclone')
            self.assertIn('config_is_local=false',command)
            self.assertIn('--non-interactive',command)
            self.assertNotIn('secret-answer',' '.join(command))
        self.assertEqual(len(hidden),1)

    @unittest.skipUnless(shutil.which('rclone'),'Debian rclone is required')
    def test_installed_rclone_reaches_headless_token_prompt_without_account_calls(self):
        config=self.base/'setup-config'; config.write_text('[safe]\ntype=drive\nscope=drive.readonly\n')
        class AtManualToken(Exception): pass
        questions=[]
        def answer(label):
            questions.append(label)
            if label.startswith('config_token'): raise AtManualToken()
            return ''
        with self.assertRaises(AtManualToken):
            configure_assistant(config,'safe','drive',self.base,prompt=answer,password=answer,write=lambda _:None)
        self.assertTrue(any(label.startswith('config_token') for label in questions))
        self.assertFalse(any(label.startswith('config_is_local') for label in questions))

    def test_terminal_uses_only_packaged_assistant_and_private_xdg_directories(self):
        self.manager.save_connection({'id':'work','provider':'drive','label':'Work','remote':'google:Folder'})
        self.manager.import_config('work','[google]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"private-token"}\n')
        original=Path.is_file
        class BeforeLaunch(Exception): pass
        with self.vault.secret_file('cloud-work') as config:
            with mock.patch.object(Path,'is_file',lambda path:True if str(path)=='/usr/bin/xfce4-terminal' else original(path)):
                with mock.patch('offlinewerk.connectors.subprocess.Popen',side_effect=BeforeLaunch()) as launched:
                    with self.assertRaises(BeforeLaunch): self.manager.runner.run(['setup','google','drive'],config=config,interactive=True)
            command=launched.call_args.args[0]; env=launched.call_args.kwargs['env']
            self.assertEqual(command[:1],['/usr/bin/xfce4-terminal'])
            self.assertIn('offlinewerk.cloud_setup',command); self.assertIn('-I',command)
            self.assertNotIn('private-token',' '.join(command))
            for key in ('XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_STATE_HOME','XDG_CACHE_HOME'):
                self.assertTrue(Path(env[key]).is_relative_to(config.parent))
                self.assertEqual(Path(env[key]).stat().st_mode & 0o777,0o700)

    def test_terminal_exit_without_completed_assistant_does_not_replace_credentials(self):
        self.manager.save_connection({'id':'work','provider':'drive','label':'Work','remote':'google:Folder'})
        config='[google]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"previous-secret"}\n'
        self.manager.import_config('work',config)
        before=self.vault.get('cloud-work')
        with mock.patch.object(self.manager.runner,'run',return_value={'output':b''}):
            self.assert_code('setup_incomplete',self.manager.configure,'work')
        self.assertEqual(self.vault.get('cloud-work'),before)

    def test_failed_schedule_waits_interval_and_config_cannot_race_a_worker(self):
        self.local()
        with self.manager.jobs.worker_lease():
            self.assert_code('busy',self.manager.import_config,'nas','[source]\ntype=local\n')
        with mock.patch.object(self.manager.runner,'run',side_effect=OfflineError('redacted','source_command_failed')):
            job=self.run_job()
        self.assertEqual(job['state'],'failed')
        self.assertEqual(self.manager.reconcile()['queued'],[])
        self.assertEqual(len(self.manager.jobs.list()),1)
        # A true login request is an explicitly enabled additional check.
        self.assertEqual(len(self.manager.reconcile(on_login=True)['queued']),1)

    def test_photo_instance_records_are_not_opened_as_connection_databases(self):
        self.manager.state.put_record('connection','photos-baseline',{'id':'photos-baseline','owner':'photo-import'})
        self.assertEqual(self.manager.connections(),[])

    def test_config_selection_encryption_scope_and_token_are_validated(self):
        self.manager.save_connection({'id':'work','provider':'drive','label':'Work','remote':'google:Folder'})
        raw='[google]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"secret-fixture"}\n[other]\ntype=local\n'
        self.manager.import_config('work',raw)
        secret=self.vault.get('cloud-work')
        self.assertIn('secret-fixture',secret); self.assertNotIn('[other]',secret)
        self.assertNotIn(b'secret-fixture',self.storage.safe_path(VAULT_PATH).read_bytes())
        self.assert_code('read_scope_required',self.manager.import_config,'work',raw.replace('drive.readonly','drive'))
        self.assert_code('authorization_required',self.manager.import_config,'work','[google]\ntype=drive\nscope=drive.readonly\n')
        self.assert_code('unsupported_config',self.manager.import_config,'work',raw.replace('[other]','impersonate = admin@example.test\n[other]'))
        self.assert_code('scope_changed',self.manager.save_connection,{'id':'work','provider':'drive','label':'Changed','remote':'google:Elsewhere'})
        self.assert_code('reserved_connection',self.manager.save_connection,{'id':'photos-user','provider':'drive','label':'Photos','remote':'google:'})

    def test_unsafe_paths_configuration_and_connection_database_fail_closed(self):
        self.local()
        for value in ('../escape','/absolute','back\\slash','name/../file','double//file','control\x00'):
            self.assert_code('unsafe_source_path',relative_path,value)
        path=self.storage.safe_path('apps/cloud/instances/nas/state.sqlite')
        outside=self.base/'outside'; outside.write_text('untouched')
        journal=path.with_name(path.name+'-journal'); journal.symlink_to(outside)
        self.assert_code('unsafe_path',self.manager.conflicts,'nas')
        self.assertEqual(outside.read_text(),'untouched'); journal.unlink()
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        path.unlink()
        self.assert_code('database_missing',self.manager.conflicts,'nas')

    def test_locked_vault_pause_resume_and_no_internet_probe_for_lan(self):
        self.local(); self.vault.lock()
        job=self.run_job()
        self.assertEqual(job['state'],'blocked-auth')
        self.assertEqual(job['error_code'],'vault_locked')
        self.vault.unlock(PASSWORD)
        self.manager.reconcile(on_login=True)
        self.assertEqual(self.manager.jobs.get(job['id'])['state'],'queued')
        self.manager.jobs.pause(job['id'])
        with mock.patch.object(self.manager.runner,'run') as command:
            self.assertEqual(self.manager.run_pending()['jobs'],[])
            command.assert_not_called()
        self.manager.jobs.resume(job['id'])
        with mock.patch.object(self.manager.runner,'run',return_value={'output':b'[]'}) as command:
            result=self.manager.run_pending()
        self.assertTrue(result['ok'])
        self.assertTrue(all(call.args[0][0]=='lsjson' and call.args[0][1].startswith('source:') for call in command.call_args_list))

    def test_refresh_is_encrypted_even_when_source_fails_and_stderr_is_not_persisted(self):
        self.manager.save_connection({'id':'work','provider':'drive','label':'Work','remote':'google:Folder'})
        raw='[google]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"old-secret"}\n'
        self.manager.import_config('work',raw)
        def failing(args,*,config,**kwargs):
            config.write_text(raw.replace('old-secret','new-refreshed-secret'))
            raise OfflineError('Do not persist secret: x','authorization_required')
        with mock.patch.object(self.manager.runner,'run',side_effect=failing):
            job=self.run_job('work')
        self.assertEqual(job['state'],'blocked-auth')
        self.assertIn('new-refreshed-secret',self.vault.get('cloud-work'))
        self.assertNotIn('secret',json.dumps(job))
        self.assertNotIn(b'new-refreshed-secret',self.storage.safe_path(VAULT_PATH).read_bytes())

    def test_second_read_mismatch_never_replaces_existing_file(self):
        dest=self.local(); dest.mkdir(exist_ok=True)
        (dest/'item').write_text('existing unrelated local copy')
        listing=[{'Path':'item','Size':3,'ModTime':'now','MimeType':'text/plain'}]
        def runner(args,**kwargs):
            if args[0]=='lsjson': return {'output':json.dumps(listing).encode()}
            if args[0]=='copyto': Path(args[2]).write_bytes(b'new'); return {'output':b''}
            if args[0]=='cat': return {'sha256':hashlib.sha256(b'bad').hexdigest(),'bytes':3}
            self.fail('unexpected source command')
        with mock.patch.object(self.manager.runner,'run',side_effect=runner):
            job=self.run_job()
        self.assertEqual(job['state'],'incomplete')
        self.assertEqual(job['result']['exceptions'][0]['reason'],'transfer_integrity')
        self.assertEqual((dest/'item').read_text(),'existing unrelated local copy')

    def test_hashless_metadata_cannot_hide_a_same_length_remote_change(self):
        dest=self.local(); current=b'old'
        listing=[{'Path':'item','Size':3,'ModTime':'1970-01-01','MimeType':'text/plain'}]
        calls=[]
        def runner(args,**kwargs):
            calls.append(args[0])
            if args[0]=='lsjson': return {'output':json.dumps(listing).encode()}
            if args[0]=='copyto': Path(args[2]).write_bytes(current); return {'output':b''}
            if args[0]=='cat': return {'sha256':hashlib.sha256(current).hexdigest(),'bytes':len(current)}
            self.fail('unexpected source command')
        with mock.patch.object(self.manager.runner,'run',side_effect=runner):
            self.assertEqual(self.run_job()['state'],'verified')
            current=b'new'; calls.clear()
            self.assertEqual(self.run_job()['state'],'verified')
            self.assertIn('copyto',calls)
            self.assertEqual((dest/'item').read_bytes(),b'new')
            calls.clear()
            self.assertEqual(self.run_job()['result']['unchanged'],1)
            self.assertIn('cat',calls); self.assertNotIn('copyto',calls)

    def test_process_boundary_removes_rclone_env_and_redacts_auth_stderr(self):
        self.local()
        program=self.base/'rclone-fixture'
        program.write_text('#!/usr/bin/python3\nimport os,sys,json\nif "fail" in sys.argv:\n sys.stderr.write("401 invalid token secret-not-for-logs")\n sys.exit(3)\nprint(json.dumps({"clean":not any(k.startswith("RCLONE_") for k in os.environ),"cwd":os.getcwd()}))\n')
        program.chmod(0o700)
        runner=RcloneRunner(self.storage,self.vault,executable=str(program))
        with self.vault.secret_file('cloud-nas') as config, mock.patch.dict(os.environ,{'RCLONE_CONFIG_SOURCE_TYPE':'malicious-override'}):
            result=json.loads(runner.run(['inspect'],config=config)['output'])
            self.assertTrue(result['clean']); self.assertEqual(result['cwd'],str(self.storage.root))
            with self.assertRaises(OfflineError) as failure: runner.run(['fail'],config=config)
            self.assertEqual(failure.exception.code,'authorization_required')
            self.assertNotIn('secret-not-for-logs',str(failure.exception))

    def test_partial_disk_loss_locks_credentials_without_false_success(self):
        self.local()
        def detach(*args,**kwargs):
            self.missing=True
            raise OfflineError('missing','volume_missing')
        job=self.manager.enqueue('nas')
        with mock.patch.object(self.manager.runner,'run',side_effect=detach):
            result=self.manager.run_pending()
        self.assertFalse(result['ok'])
        self.assertEqual(result['jobs'][0]['state'],'blocked-disk')
        self.assertFalse(result['jobs'][0]['persisted'])
        self.missing=False
        self.assertFalse(self.vault.status()['unlocked'])
        self.assertEqual(self.manager.jobs.get(job['id'])['state'],'running')
        with self.manager.jobs.worker_lease(): self.manager.jobs.recover_running()
        self.assertEqual(self.manager.jobs.get(job['id'])['state'],'interrupted')


def office_bytes(folder):
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w') as archive:
        archive.writestr('[Content_Types].xml','fixture container, not reader acceptance')
        archive.writestr(folder+'/document.xml','fixture')
    return data.getvalue()


class GoogleFixture:
    def __init__(self, *, unsupported=False, change=False, missing_pdf=False):
        self.calls=[]; self.listings=0; self.change=change; self.missing_pdf=missing_pdf
        self.source=[{'Path':name,'Size':-1,'ModTime':'2026-01-01','MimeType':'application/vnd.google-apps.'+kind,'ID':kind,'OrigID':kind} for name,kind in [('Manual','document'),('Inventory','spreadsheet'),('Briefing','presentation')]]
        if unsupported: self.source.append({'Path':'Survey','Size':-1,'ModTime':'2026-01-01','MimeType':'application/vnd.google-apps.form','ID':'form','OrigID':'form'})
        self.data={}
        for row,extension,folder in zip(self.source,['.docx','.xlsx','.pptx'],['word','xl','ppt']):
            self.data[row['Path']+extension]=office_bytes(folder)
            self.data[row['Path']+'.pdf']=b'%PDF-1.4\nfixture, not full PDF reader acceptance'

    def run(self,args,*,config,guard=lambda:None,**kwargs):
        self.calls.append(args); guard()
        if args[0]=='lsjson':
            self.listings+=1
            if '--drive-show-all-gdocs' in args:
                rows=[dict(row) for row in self.source]
                if self.change and self.listings>=4: rows[0]['ModTime']='2026-01-02'
            else:
                pdf=args[args.index('--drive-export-formats')+1]=='pdf'
                rows=[]
                for row,extension in zip(self.source,['.docx','.xlsx','.pptx']):
                    if pdf and self.missing_pdf and row['ID']=='document': continue
                    path=row['Path']+('.pdf' if pdf else extension)
                    rows.append({**row,'Path':path,'Size':-1,'MimeType':'application/pdf' if pdf else 'application/office'})
            return {'output':json.dumps(rows).encode()}
        if args[0]=='copyto':
            assert '--drive-show-all-gdocs' not in args
            Path(args[2]).write_bytes(self.data[args[1].split('/')[-1]])
            return {'output':b''}
        raise AssertionError('Only selected source list/copy operations are expected')


class GoogleExportTests(ConnectorFixture):
    def google(self, **kwargs):
        fixture=GoogleFixture(**kwargs); self.manager.runner=fixture
        self.manager.save_connection({'id':'google','provider':'drive','label':'Google fixture','remote':'native:Docs'})
        self.manager.import_config('google','[native]\ntype=drive\nscope=drive.readonly\ntoken={"access_token":"fixture"}\n')
        return fixture

    def test_docs_sheets_slides_have_both_editable_and_pdf_exports(self):
        runner=self.google(); job=self.run_job('google')
        self.assertEqual(job['state'],'verified',job)
        files=self.storage.safe_path('apps/cloud/instances/google/files')
        for name in ('exports/editable/Manual.docx','exports/editable/Inventory.xlsx','exports/editable/Briefing.pptx','exports/pdf/Manual.pdf','exports/pdf/Inventory.pdf','exports/pdf/Briefing.pdf'):
            self.assertTrue((files/name).is_file(),name)
        self.assertEqual(job['result']['copied'],6)
        self.assertEqual(runner.listings,6)
        self.assertFalse(job['result']['provider_snapshot'])

    def test_unsupported_objects_and_missing_variant_are_incomplete(self):
        self.google(unsupported=True,missing_pdf=True)
        job=self.run_job('google')
        self.assertEqual(job['state'],'incomplete')
        reasons={item['reason'] for item in job['result']['exceptions']}
        self.assertEqual(reasons,{'unsupported_google_object','missing_export_variant'})
        self.assertFalse(self.storage.safe_path('apps/cloud/instances/google/files/exports/pdf/Manual.pdf').exists())

    def test_concurrent_source_change_does_not_claim_snapshot_or_verified(self):
        self.google(change=True)
        job=self.run_job('google')
        self.assertEqual(job['state'],'incomplete')
        self.assertIn('source_changed_during_import',[item['reason'] for item in job['result']['exceptions']])
