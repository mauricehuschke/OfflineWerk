"""Durable queue state and exclusion, using actual SQLite files and flock."""
import json
import sqlite3
from types import SimpleNamespace
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.jobs import JobQueue
from offlinewerk.platform import AppPlatform


class JobTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        patcher=mock.patch('offlinewerk.storage.shutil.disk_usage',return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3))
        patcher.start(); self.addCleanup(patcher.stop)
        AppPlatform(self.storage).migrate()
        self.now=1000
        self.jobs=JobQueue(self.storage,clock=lambda:self.now)

    def test_persistence_deduplication_checkpoints_and_retry_bounds(self):
        job=self.jobs.enqueue('cloud-sync','drive-one',{'mode':'inventory-and-change-copy'})
        self.assertEqual(self.jobs.enqueue('cloud-sync','drive-one')['id'],job['id'])
        other=JobQueue(self.storage,clock=lambda:self.now)
        self.assertEqual(other.claim()['attempts'],1)
        other.set(job['id'],'running',checkpoint={'completed':8,'total':12})
        self.assertEqual(self.jobs.get(job['id'])['checkpoint']['completed'],8)
        other.set(job['id'],'offline',error_code='source_offline',retry_after=300)
        self.assertIsNone(self.jobs.claim())
        self.now+=301
        self.assertEqual(self.jobs.claim()['attempts'],2)
        self.jobs.set(job['id'],'offline')
        self.assertEqual(self.jobs.claim()['attempts'],3)
        self.jobs.set(job['id'],'offline')
        self.assertIsNone(self.jobs.claim())
        self.assertEqual(self.jobs.get(job['id'])['automatic_attempts_remaining'],0)
        self.jobs.resume(job['id'])
        self.assertEqual(self.jobs.claim()['attempts'],1)
        self.jobs.set(job['id'],'verified',result={'ok':True})
        self.assertNotEqual(self.jobs.enqueue('cloud-sync','drive-one')['id'],job['id'])

    def test_pause_resume_and_stale_worker_cannot_claim_success(self):
        job=self.jobs.enqueue('cloud-sync','nas')
        self.jobs.claim()
        self.assert_code('busy',self.jobs.resume,job['id'])
        self.jobs.pause(job['id'])
        self.assertIsNone(self.jobs.claim())
        self.assert_code('job_paused',self.jobs.set,job['id'],'verified',result={'ok':True})
        self.jobs.resume(job['id'])
        self.assertEqual(self.jobs.claim()['id'],job['id'])

    def test_worker_lease_excludes_others_and_recovers_interrupted_work(self):
        job=self.jobs.enqueue('cloud-sync','nas')
        self.jobs.claim()
        self.assert_code('worker_lease_required',self.jobs.recover_running)
        def claim_other_worker():
            with JobQueue(self.storage).worker_lease(): pass
        with self.jobs.worker_lease():
            self.assert_code('busy',claim_other_worker)
            self.jobs.recover_running()
            self.assertEqual(self.jobs.get(job['id'])['state'],'interrupted')
            self.assertEqual(self.jobs.claim()['attempts'],2)
        claim_other_worker()

    def test_schema_wal_and_sidecar_links_fail_without_replacing_data(self):
        self.jobs.enqueue('cloud-sync','nas')
        path=self.storage.safe_path('system/jobs/jobs.sqlite')
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        outside=self.base/'outside'; outside.write_text('untouched')
        sidecar=path.with_name(path.name+'-journal'); sidecar.symlink_to(outside)
        self.assert_code('unsafe_path',self.jobs.list)
        self.assertEqual(outside.read_text(),'untouched'); sidecar.unlink()
        with sqlite3.connect(path) as db: db.execute('PRAGMA user_version=9')
        before=path.read_bytes()
        self.assert_code('schema_incompatible',self.jobs.enqueue,'cloud-sync','other')
        self.assertEqual(path.read_bytes(),before)
        with sqlite3.connect(path) as db:
            db.execute('PRAGMA user_version=1'); db.execute('PRAGMA journal_mode=WAL')
        self.assert_code('database_incompatible',self.jobs.list)

    def test_disk_loss_and_record_bounds(self):
        job=self.jobs.enqueue('cloud-sync','nas')
        self.assert_code('invalid_request',self.jobs.set,job['id'],'made-up')
        self.assert_code('invalid_request',self.jobs.set,job['id'],'running',checkpoint={'too_large':'x'*70000})
        self.missing=True
        self.assert_code('volume_missing',self.jobs.claim)
        self.missing=False
        self.assertEqual(self.jobs.get(job['id'])['state'],'queued')
