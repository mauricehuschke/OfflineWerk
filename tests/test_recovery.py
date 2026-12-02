"""Real SQLite snapshots, verified imports and atomic empty-volume rebind."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import sqlite3
from unittest import mock

from offlinewerk.errors import OfflineError
from offlinewerk.recovery import RecoveryManager, import_tree
from offlinewerk.storage import register_volume
from offlinewerk.vault import CredentialVault
from test_storage import VolumeFixture


class RecoveryTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        space = mock.patch('offlinewerk.storage.shutil.disk_usage', return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3))
        space.start()
        self.addCleanup(space.stop)
        self.backup_mount=self.base/'backup-device'
        self.backup_mount.mkdir()
        self.destination=self.backup_mount/'snapshot'
        self.destination_info={'filesystem_uuid':'backup-uuid','device':'fake-physical-backup'}
        self.inspector=lambda path,store:copy.deepcopy(self.destination_info)
        self.recovery=RecoveryManager(self.storage,destination_inspector=self.inspector)
        self.storage.safe_path('work/note.txt').write_text('original personal note')

    def test_real_sqlite_online_backup_includes_wal_and_preserves_old_snapshot(self):
        db_path=self.storage.safe_path('state/app.sqlite')
        db=sqlite3.connect(db_path)
        self.addCleanup(db.close)
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE note(body TEXT)')
        db.execute('INSERT INTO note VALUES (?)',('committed in WAL',))
        db.commit()
        result=self.recovery.backup(self.destination)
        self.assertTrue(result['verified'])
        manifest=self.recovery.verify(self.destination)
        self.assertFalse(any(row['path'].endswith(('-wal','-shm','-journal')) for row in manifest['files']))
        db.execute('INSERT INTO note VALUES (?)',('later user edit',));db.commit()
        with sqlite3.connect(self.destination/'data/state/app.sqlite') as copied:
            self.assertEqual(copied.execute('SELECT body FROM note').fetchall(),[('committed in WAL',)])
        self.assertEqual((self.destination/'data/work/note.txt').read_text(),'original personal note')

    def test_tamper_missing_extra_files_and_symlinks_are_rejected(self):
        self.recovery.backup(self.destination)
        target=self.destination/'data/work/note.txt'
        target.write_text('tampered')
        self.assert_code('backup_corrupt',self.recovery.verify,self.destination)
        target.write_text('original personal note')
        extra=self.destination/'data/work/unlisted.txt'
        extra.write_text('not in manifest')
        self.assert_code('backup_corrupt',self.recovery.verify,self.destination)
        extra.unlink();target.unlink();target.symlink_to(self.storage.safe_path('work/note.txt'))
        self.assert_code('unsafe_path',self.recovery.verify,self.destination)

    def test_backup_cannot_use_source_filesystem_or_overwrite_destination(self):
        real=RecoveryManager(self.storage)
        self.assert_code('backup_same_device',real.backup,self.storage.safe_path('work/backup'))
        self.recovery.backup(self.destination)
        self.assert_code('backup_destination',self.recovery.backup,self.destination)

    def test_missing_disk_and_changed_backup_target_never_publish_success(self):
        self.missing=True
        self.assert_code('volume_missing',self.recovery.backup,self.destination)
        self.assertFalse(self.destination.exists())
        self.missing=False
        count=0
        def changed(path,store):
            nonlocal count
            count+=1
            return {'id':'first' if count<4 else 'second'}
        recovery=RecoveryManager(self.storage,destination_inspector=changed)
        self.assert_code('device_changed',recovery.backup,self.destination)
        self.assertFalse(self.destination.exists())
        self.assertFalse(list(self.backup_mount.glob('.offlinewerk-backup-*')))

    def test_restore_keeps_user_edits_and_rejects_live_overwrite(self):
        self.recovery.backup(self.destination)
        self.storage.safe_path('work/note.txt').write_text('later local edit')
        result=self.recovery.restore(self.destination)
        self.assertTrue(result['live_data_unchanged'])
        self.assertEqual(self.storage.safe_path('work/note.txt').read_text(),'later local edit')
        self.assertEqual(self.storage.safe_path(result['path']+'/data/work/note.txt').read_text(),'original personal note')
        self.assert_code('restore_would_overwrite',self.recovery.activate_empty_volume,result['restore_id'],result['activation_confirmation'])
        self.assertEqual(self.storage.safe_path('work/note.txt').read_text(),'later local edit')

    def test_empty_second_volume_activation_rebinds_original_identity_and_vault(self):
        vault=CredentialVault(self.storage)
        vault.create('portable long passphrase')
        vault.put('token','encrypted portable secret')
        self.recovery.backup(self.destination)
        target_mount=self.base/'replacement-device';target_mount.mkdir()
        info={**self.info,'filesystem_uuid':'replacement-uuid'}
        target=register_volume(target_mount,'replacement-uuid',inspector=lambda _:dict(info))
        recovery=RecoveryManager(target,destination_inspector=self.inspector)
        restored=recovery.restore(self.destination)
        result=recovery.activate_empty_volume(restored['restore_id'],restored['activation_confirmation'])
        self.assertTrue(result['requires_host_binding'])
        rebound=register_volume(target_mount,'replacement-uuid',inspector=lambda _:dict(info))
        self.assertEqual(rebound.volume_id,self.storage.volume_id)
        self.assertEqual(rebound.safe_path('work/note.txt').read_text(),'original personal note')
        reopened=CredentialVault(rebound)
        reopened.unlock('portable long passphrase')
        self.assertEqual(reopened.get('token'),'encrypted portable secret')
        self.assertTrue((target_mount/result['previous_empty_library']).is_dir())
        self.storage.validate()

    def test_import_hashes_files_preserves_source_and_refuses_overlap_and_links(self):
        source=self.base/'old-data';source.mkdir()
        (source/'manifest.json').write_text('this is a user document')
        (source/'empty-directory').mkdir()
        (source/'photo.txt').write_text('photo sample')
        result=import_tree(self.storage,source,'first-import')
        self.assertEqual(result['files'],2)
        destination=self.storage.safe_path(result['path'])
        self.assertEqual((destination/'manifest.json').read_text(),'this is a user document')
        self.assertTrue((destination/'empty-directory').is_dir())
        self.assertEqual((source/'photo.txt').read_text(),'photo sample')
        self.assert_code('already_exists',import_tree,self.storage,source,'first-import')
        self.assert_code('unsafe_path',import_tree,self.storage,self.storage.root,'overlap')
        (source/'link').symlink_to(self.storage.root,target_is_directory=True)
        self.assert_code('unsafe_path',import_tree,self.storage,source,'unsafe-import')

    def test_import_and_restore_refuse_active_mutation_lock(self):
        self.recovery.backup(self.destination)
        source=self.base/'old-data';source.mkdir()
        with self.storage.lock():
            self.assert_code('busy',import_tree,self.storage,source,'busy')
            self.assert_code('busy',self.recovery.restore,self.destination)
