"""Durable bounded work queue on the registered HDD; workers are fixed code."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import sqlite3
import threading
import time
import uuid

from .errors import OfflineError
from .platform import AppPlatform
from .storage import identifier, fsync_directory

APPLICATION_ID = 0x4F574A31
STATES = {'queued','running','paused','offline','blocked-auth','blocked-disk','insufficient-space','failed','verified','incomplete','interrupted','cancelled'}
ACTIVE = {'queued','running','paused','offline','blocked-auth','blocked-disk','insufficient-space','interrupted'}


def database_path(storage, relative, *, create=False):
    """Check rollback journals before SQLite can follow a sidecar or create WAL."""
    path=storage.safe_path(relative)
    for suffix in ('-journal','-wal','-shm'):
        sidecar=storage.safe_path(relative+suffix)
        if sidecar.exists() and (not sidecar.is_file() or sidecar.stat().st_nlink!=1):
            raise OfflineError('A database sidecar is unsafe.','unsafe_path')
    if path.exists():
        if not path.is_file() or path.stat().st_nlink!=1:
            raise OfflineError('Expected a private regular database.','unsafe_path')
        with path.open('rb') as handle: header=handle.read(100)
        if len(header)<100 or not header.startswith(b'SQLite format 3\x00'):
            raise OfflineError('The database is corrupt.','database_corrupt')
        if header[18:20]!=b'\x01\x01':
            raise OfflineError('Only rollback-journal databases are supported.','database_incompatible')
    elif create:
        descriptor=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        os.close(descriptor)
        fsync_directory(path.parent)
    return path


class JobQueue:
    def __init__(self, storage, *, clock=None):
        self.storage = storage
        self.clock = clock or time.time
        self._worker_owner=None

    @contextlib.contextmanager
    def _db(self, write=False):
        self.storage.validate()
        if not AppPlatform(self.storage).status()['ready']:
            raise OfflineError('Prepare application data before scheduling jobs.', 'layout_required')
        path = self.storage.safe_path('system/jobs/jobs.sqlite')
        if not path.exists() and not write:
            yield None
            return
        if write:
            path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fresh = not path.exists()
        path=database_path(self.storage,'system/jobs/jobs.sqlite',create=fresh and write)
        db = sqlite3.connect(path if write else path.as_uri()+'?mode=ro', uri=not write, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute('PRAGMA trusted_schema=OFF')
            db.enable_load_extension(False)
            db.execute('PRAGMA temp_store=MEMORY')
            if fresh:
                db.execute('PRAGMA journal_mode=DELETE')
                db.execute('PRAGMA synchronous=EXTRA')
                db.execute(f'PRAGMA application_id={APPLICATION_ID}')
                db.execute('PRAGMA user_version=1')
                db.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY, kind TEXT NOT NULL, target TEXT NOT NULL, payload TEXT NOT NULL, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL, updated_at REAL NOT NULL, next_retry_at REAL NOT NULL DEFAULT 0, checkpoint TEXT NOT NULL DEFAULT "{}", result TEXT, error_code TEXT)')
                db.execute('CREATE INDEX queue_state ON jobs(state,next_retry_at,created_at)')
                db.commit()
            if db.execute('PRAGMA application_id').fetchone()[0] != APPLICATION_ID or db.execute('PRAGMA user_version').fetchone()[0] != 1:
                raise OfflineError('The job database schema is incompatible.', 'schema_incompatible')
            if db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]:
                raise OfflineError('Unexpected executable database schema objects.','database_incompatible')
            if write:
                db.execute('PRAGMA synchronous=EXTRA')
                db.execute('BEGIN IMMEDIATE')
            yield db
            self.storage.validate()
            if write:
                db.commit()
        except BaseException:
            if db.in_transaction: db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _record(row):
        value={key:json.loads(row[key]) if key in {'payload','checkpoint','result'} and row[key] is not None else row[key] for key in row.keys()}
        value['automatic_attempts_remaining']=max(0,3-value['attempts'])
        return value

    def list(self, limit=100):
        if type(limit) is not int or not 1<=limit<=1000:
            raise OfflineError('Invalid job limit.','invalid_request')
        with self._db() as db:
            return [] if db is None else [self._record(r) for r in db.execute('SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?', (limit,))]

    def get(self, job_id):
        with self._db() as db:
            row=db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone() if db else None
            if row is None: raise OfflineError('Job not found.','not_found')
            return self._record(row)

    def active_for(self, kind, target):
        identifier(kind); identifier(target)
        with self._db() as db:
            if db is None: return None
            marks=','.join('?' for _ in ACTIVE)
            row=db.execute(f'SELECT * FROM jobs WHERE kind=? AND target=? AND state IN ({marks}) ORDER BY created_at DESC LIMIT 1',(kind,target,*sorted(ACTIVE))).fetchone()
            return self._record(row) if row else None

    def enqueue(self, kind, target, payload=None):
        identifier(kind); identifier(target)
        payload=payload or {}
        raw=json.dumps(payload,allow_nan=False)
        if not isinstance(payload,dict) or len(raw)>16384:
            raise OfflineError('Invalid job payload.','invalid_request')
        with self.storage.lock(), self._db(True) as db:
            rows=db.execute('SELECT * FROM jobs WHERE kind=? AND target=? ORDER BY created_at DESC',(kind,target)).fetchall()
            current=next((r for r in rows if r['state'] in ACTIVE),None)
            if current: return self._record(current)
            if db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]>=100000:
                raise OfflineError('Job history limit reached; export and review retained jobs.','job_limit')
            job_id=uuid.uuid4().hex; now=self.clock()
            db.execute('INSERT INTO jobs(id,kind,target,payload,state,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',(job_id,kind,target,raw,'queued',now,now))
            return self._record(db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone())

    def set(self, job_id, state, *, checkpoint=None, result=None, error_code=None, retry_after=0):
        if state not in STATES or type(retry_after) not in (int,float) or not 0<=retry_after<=86400:
            raise OfflineError('Invalid job state.','invalid_request')
        if error_code is not None and (not isinstance(error_code,str) or len(error_code)>80):
            raise OfflineError('Invalid job error code.','invalid_request')
        with self.storage.lock(), self._db(True) as db:
            current=db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
            if current is None: raise OfflineError('Job not found.','not_found')
            if current['state']=='paused' and state in {'running','verified','incomplete'}:
                raise OfflineError('The job was paused.','job_paused')
            data=json.dumps(checkpoint if checkpoint is not None else json.loads(current['checkpoint']),allow_nan=False)
            rendered=json.dumps(result,allow_nan=False) if result is not None else None
            if len(data)>65536 or rendered and len(rendered)>65536: raise OfflineError('Job record exceeds its limit.','invalid_request')
            db.execute('UPDATE jobs SET state=?,updated_at=?,next_retry_at=?,checkpoint=?,result=?,error_code=? WHERE id=?',(state,self.clock(),self.clock()+retry_after,data,rendered,error_code,job_id))
            return self._record(db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone())

    def claim(self, kind='cloud-sync'):
        identifier(kind)
        with self.storage.lock(), self._db(True) as db:
            row=db.execute("SELECT * FROM jobs WHERE kind=? AND state IN ('queued','offline','interrupted','blocked-disk') AND next_retry_at<=? AND attempts<3 ORDER BY created_at LIMIT 1",(kind,self.clock())).fetchone()
            if row is None: return None
            db.execute("UPDATE jobs SET state='running',attempts=attempts+1,updated_at=? WHERE id=?",(self.clock(),row['id']))
            return self._record(db.execute('SELECT * FROM jobs WHERE id=?',(row['id'],)).fetchone())

    def pause(self, job_id):
        return self.set(job_id,'paused')

    def resume(self, job_id):
        with self.storage.lock(), self._db(True) as db:
            row=db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
            if row is None: raise OfflineError('Job not found.','not_found')
            if row['state']=='running': raise OfflineError('Pause the running job first.','busy')
            db.execute("UPDATE jobs SET state='queued',attempts=0,error_code=NULL,next_retry_at=0,updated_at=? WHERE id=?",(self.clock(),job_id))
            return self._record(db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone())

    def recover_running(self, kind='cloud-sync'):
        # Caller holds worker_lease, proving no competing worker owns this queue.
        if self._worker_owner!=threading.get_ident():
            raise OfflineError('Recovery requires the exclusive worker lease.','worker_lease_required')
        with self.storage.lock(), self._db(True) as db:
            db.execute("UPDATE jobs SET state='interrupted',error_code='worker_interrupted',updated_at=? WHERE state='running' AND kind=?",(self.clock(),kind))

    @contextlib.contextmanager
    def worker_lease(self):
        self.storage.validate()
        if not AppPlatform(self.storage).status()['ready']:
            raise OfflineError('Prepare application data before cloud work.','layout_required')
        lock_path=self.storage.safe_path('system/jobs/worker.lock')
        lock_path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        descriptor=os.open(lock_path,os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        root_fd=None; acquired=False
        try:
            root_fd=os.open(self.storage.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try: fcntl.flock(descriptor,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as exc: raise OfflineError('Another durable worker is active.','busy') from exc
            acquired=True
            self.storage.validate()
            self._worker_owner=threading.get_ident()
            yield
        finally:
            if acquired: self._worker_owner=None
            if root_fd is not None: os.close(root_fd)
            os.close(descriptor)
