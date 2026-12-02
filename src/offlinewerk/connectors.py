"""One-way, inventoried cloud acquisition with portable encrypted credentials.

Incremental means a complete source listing followed by changed-file copies.
Provider change cursors and account-wide snapshots are not claimed.
"""
from __future__ import annotations

import configparser
import contextlib
import copy
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import selectors
import signal
import sqlite3
import subprocess
import time
import urllib.parse
import uuid
import zipfile

from .errors import OfflineError
from .jobs import JobQueue, database_path
from .platform import AppState, AppPlatform
from .storage import fsync_directory, identifier

DATABASE_ID = 0x4F574331
MAX_LIST_BYTES = 64 * 1024**2
MAX_OBJECTS = 100000
MAX_FILE_BYTES = 2 * 1024**4
MAX_CONFIG_BYTES = 512 * 1024
REMOTE_RE = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}:[^\x00-\x1f\x7f]*\Z')
GOOGLE_DOCUMENTS = {'application/vnd.google-apps.document':'.docx','application/vnd.google-apps.spreadsheet':'.xlsx','application/vnd.google-apps.presentation':'.pptx'}
PROVIDERS = {
 'drive': {'id':'drive','backend':'drive','title':{'en':'Google Drive and Docs','de':'Google Drive und Docs'},'endpoint_policy':'oauth','supports_native_exports':True,
  'config_keys':['type','client_id','client_secret','scope','token','root_folder_id','team_drive','shared_with_me'],
  'instructions':{'en':['Create a connection for the selected Drive folder.','Unlock the OfflineWerk vault, then open the rclone setup assistant or import the selected existing rclone remote.','Choose the drive backend and read-only Drive scope. Confirm the real Google consent screen; OfflineWerk supplies no new OAuth client identity.','Select your folder. Native Docs, Sheets and Slides are exported separately as editable Office files and PDF. Start the first import, then review coverage.'], 'de':['Lege eine Verbindung für den gewählten Drive-Ordner an.','Entsperre den OfflineWerk-Tresor und öffne den rclone-Assistenten oder importiere das gewählte vorhandene rclone-Remote.','Wähle das Backend drive und den Nur-Lese-Drive-Bereich. Prüfe den tatsächlichen Google-Zustimmungsdialog; OfflineWerk liefert keine neue OAuth-Clientidentität.','Wähle den Ordner. Native Docs, Sheets und Slides werden getrennt als bearbeitbare Office-Dateien und PDF exportiert. Starte den Erstimport und prüfe die Abdeckung.']},
  'limitations':{'en':['Selected visible files only; comments, sharing permissions and full revision history are outside this import.','Google Forms, unsupported native objects and failed/oversized exports remain explicit exceptions. Paired exports are checked against before/after observations, not an atomic provider snapshot.'],'de':['Nur ausgewählte sichtbare Dateien; Kommentare, Freigaberechte und vollständige Versionsgeschichte sind nicht Teil dieses Imports.','Google Forms, nicht unterstützte native Objekte und fehlgeschlagene/zu große Exporte bleiben sichtbare Ausnahmen. Exportpaare werden gegen Beobachtungen vor und nach dem Lauf geprüft, nicht als atomarer Anbieter-Snapshot.']}},
 'onedrive': {'id':'onedrive','backend':'onedrive','title':{'en':'Microsoft OneDrive','de':'Microsoft OneDrive'},'endpoint_policy':'oauth','supports_native_exports':False,
  'config_keys':['type','client_id','client_secret','token','drive_id','drive_type','region','access_scopes','tenant'],
  'instructions':{'en':['Choose OneDrive Personal or the intended Business/SharePoint document library in rclone config.','Use the real Microsoft consent flow; tenant administrator restrictions can block access.','Review the granted scopes. The worker performs read/list operations and never uploads or deletes remote files.','Select the root folder, run the first import and inspect exclusions before enabling the schedule.'],'de':['Wähle in rclone config OneDrive Personal oder die gewünschte Business-/SharePoint-Dokumentbibliothek.','Verwende den tatsächlichen Microsoft-Zustimmungsablauf; Mandantenregeln können den Zugriff verhindern.','Prüfe die erteilten Berechtigungen. Der Worker liest und listet, lädt aber keine entfernten Dateien hoch und löscht sie nicht.','Wähle den Stammordner, starte den Erstimport und prüfe Ausnahmen vor Aktivierung des Zeitplans.']},
  'limitations':{'en':['Personal and Business/library scopes are distinct. OneNote and unsupported Microsoft 365 objects are not converted into readable offline notebooks.','A full metadata scan is used; no durable Microsoft Graph delta cursor is claimed.'],'de':['Personal- und Business-/Bibliotheksbereiche sind getrennt. OneNote und nicht unterstützte Microsoft-365-Objekte werden nicht in lesbare Offline-Notizbücher umgewandelt.','Es erfolgt ein vollständiger Metadatenscan; ein dauerhafter Microsoft-Graph-Delta-Cursor wird nicht behauptet.']}},
 'synology': {'id':'synology','backend':'webdav','title':{'en':'Synology NAS — HTTPS WebDAV','de':'Synology NAS — HTTPS-WebDAV'},'endpoint_policy':'https','supports_native_exports':False,
  'config_keys':['type','url','vendor','user','pass'],
  'instructions':{'en':['Enable HTTPS WebDAV on your NAS and use a certificate trusted by the OfflineWerk host.','Create a dedicated read-only account for the selected shared folders.','Configure a webdav remote with vendor other and the exact LAN hostname or address. Do not disable certificate checks.','Run the first import while the NAS is reachable. LAN access works without public Internet.'],'de':['Aktiviere HTTPS-WebDAV auf deinem NAS und verwende ein vom OfflineWerk-Host vertrautes Zertifikat.','Erstelle ein eigenes Nur-Lese-Konto für die ausgewählten Freigaben.','Konfiguriere ein webdav-Remote mit vendor other und dem genauen LAN-Hostnamen bzw. der Adresse. Deaktiviere die Zertifikatsprüfung nicht.','Starte den Erstimport bei erreichbarem NAS. LAN-Zugriff funktioniert ohne öffentliches Internet.']},
  'limitations':{'en':['Files only; NAS applications, system configuration and Hyper Backup .hbk restore semantics need separate tools and acceptance.','This adapter uses file inventories and byte verification, not a NAS snapshot API.'],'de':['Nur Dateien; NAS-Anwendungen, Systemkonfiguration und Wiederherstellung aus Hyper-Backup-.hbk benötigen eigene Werkzeuge und Abnahme.','Dieser Adapter verwendet Dateiinventare und Byteprüfung, keine NAS-Snapshot-API.']}}
}


def provider_registry():
    result=copy.deepcopy(PROVIDERS)
    try:
        from .cloud_providers_extra import PROVIDERS as extra
    except ImportError:
        extra={}
    for key,value in extra.items():
        if key in result: raise OfflineError('Duplicate packaged provider identity.','provider_conflict')
        result[key]=copy.deepcopy(value)
    return result


def provider_specs(language='en'):
    if language not in {'en','de'}: raise OfflineError('Unsupported language.','invalid_language')
    return [{**{k:v for k,v in spec.items() if k not in {'title','instructions','limitations','config_keys'}},'title':spec['title'][language],'instructions':spec['instructions'][language],'limitations':spec['limitations'][language]} for spec in provider_registry().values()]


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def relative_path(value):
    if not isinstance(value,str) or not value or len(value.encode('utf-8'))>4096 or '\\' in value or any(ord(c)<32 for c in value) or '\x7f' in value:
        raise OfflineError('Unsupported source filename.','unsafe_source_path')
    path=PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or path.as_posix()!=value or value in {'.','..'}:
        raise OfflineError('Unsafe source path.','unsafe_source_path')
    return value


def file_digest(path, guard=lambda:None):
    path=Path(path)
    if path.is_symlink() or not path.is_file(): raise OfflineError('Expected a regular managed file.','unsafe_path')
    result=hashlib.sha256(); size=0
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as handle:
        while data:=handle.read(1024**2):
            guard(); result.update(data); size+=len(data)
            if size>MAX_FILE_BYTES: raise OfflineError('File exceeds the configured import bound.','file_too_large')
    return result.hexdigest(),size


def _error_class(text, code):
    value=text.lower()
    if any(term in value for term in ('invalid_grant','unauthorized','invalid token','token expired','empty token','invalid authentication credentials','accessdenied','access denied','permission denied','401','403','authentication failed')):
        return 'authorization_required'
    if any(term in value for term in ('no such host','network is unreachable','connection refused','i/o timeout','timeout','temporary failure','connection reset','dial tcp','429','rate limit')):
        return 'source_offline'
    if code==0: return None
    return 'source_command_failed'


class RcloneRunner:
    def __init__(self, storage, vault, *, executable=None):
        self.storage=storage; self.vault=vault
        self.executable=executable or ('/usr/bin/rclone' if Path('/usr/bin/rclone').is_file() else None)

    def run(self, args, *, config, guard=lambda:None, hash_output=False, maximum=MAX_LIST_BYTES, interactive=False):
        if not self.executable: raise OfflineError('The Debian rclone package is unavailable.','tool_missing')
        self.storage.validate()
        cache=self.storage.safe_path('apps/cloud/cache/rclone'); cache.mkdir(mode=0o700,parents=True,exist_ok=True)
        temporary=self.storage.safe_path('apps/cloud/cache/tmp'); temporary.mkdir(mode=0o700,parents=True,exist_ok=True)
        env={k:v for k,v in os.environ.items() if not k.startswith('RCLONE_')}
        env.update(XDG_CACHE_HOME=str(cache),TMPDIR=str(temporary))
        command=[self.executable,'--config',str(config),'--cache-dir',str(cache),*args]
        if interactive:
            terminal='/usr/bin/xfce4-terminal'
            if not Path(terminal).is_file(): raise OfflineError('The Xfce terminal is unavailable.','tool_missing')
            if len(args)!=3 or args[0]!='setup' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',args[1]) or args[2] not in provider_registry():
                raise OfflineError('Only the fixed headless setup assistant can be launched.','invalid_config')
            for key,folder in [('XDG_CONFIG_HOME','terminal-config'),('XDG_DATA_HOME','terminal-data'),('XDG_STATE_HOME','terminal-state'),('XDG_CACHE_HOME','terminal-cache')]:
                private=Path(config).parent/folder; private.mkdir(mode=0o700,exist_ok=True)
                env[key]=str(private)
            command=[terminal,'--disable-server','--title=OfflineWerk cloud setup','--execute',
                     '/usr/bin/python3','-I','-m','offlinewerk.cloud_setup','--config',str(config),
                     '--remote',args[1],'--provider',args[2],'--cache-dir',str(cache)]
        process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,cwd=self.storage.root,start_new_session=True)
        output=bytearray(); errors=bytearray(); digest=hashlib.sha256(); count=0
        selector=selectors.DefaultSelector()
        for stream,tag in [(process.stdout,'out'),(process.stderr,'err')]:
            os.set_blocking(stream.fileno(),False); selector.register(stream,selectors.EVENT_READ,tag)
        deadline=time.monotonic()+(3600 if interactive else 8*3600)
        try:
            while selector.get_map():
                self.storage.validate(); guard()
                if not self.vault.status()['unlocked']: raise OfflineError('Unlock the vault to continue.','vault_locked')
                self.storage.ensure_space(0)
                if time.monotonic()>deadline: raise OfflineError('The source command exceeded its time budget.','source_timeout')
                for key,_ in selector.select(0.5):
                    data=os.read(key.fileobj.fileno(),1024**2)
                    if not data:
                        selector.unregister(key.fileobj); continue
                    if key.data=='out':
                        count+=len(data)
                        if count>maximum: raise OfflineError('Source output exceeds the bounded inventory/file limit.','inventory_limit')
                        if hash_output: digest.update(data)
                        elif not interactive: output.extend(data)
                    elif len(errors)<65536:
                        errors.extend(data[:65536-len(errors)])
            code=process.wait(timeout=10)
            self.storage.validate(); guard()
            category=_error_class(errors.decode('utf-8',errors='replace'),code)
            if code:
                raise OfflineError('The source operation failed; check connectivity, authorization and the selected scope.',category)
            return {'output':bytes(output),'sha256':digest.hexdigest() if hash_output else None,'bytes':count,'returncode':code}
        finally:
            selector.close()
            if process.poll() is None:
                with contextlib.suppress(ProcessLookupError): os.killpg(process.pid,signal.SIGTERM)
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError): os.killpg(process.pid,signal.SIGKILL)
                    process.wait(timeout=5)
            process.stdout.close(); process.stderr.close()


class ConnectorManager:
    def __init__(self, storage, vault, jobs=None, runner=None, *, providers=None):
        self.storage=storage; self.vault=vault
        self.jobs=jobs or JobQueue(storage)
        self.runner=runner or RcloneRunner(storage,vault)
        self.registry=providers or provider_registry()
        self.state=AppState(storage,'cloud')
        self._guard_checked={}

    def providers(self, language='en'):
        return provider_specs(language)

    def _connection(self, connection_id):
        identifier(connection_id)
        if connection_id.startswith('photos-'): raise OfflineError('This identity is reserved for photo archive imports.','reserved_connection')
        record=self.state.get_record('connection',connection_id)['data']
        value=self._validate_connection(record)
        if value['id']!=connection_id: raise OfflineError('Connection ownership does not match.','invalid_connection')
        return value

    def connections(self):
        result=[]
        for record in self.state.list_records('connection',limit=1000):
            if record['id'].startswith('photos-'): continue
            value=self._validate_connection(record['data']); value['revision']=record['revision']
            if value['id']!=record['id']: raise OfflineError('Connection ownership does not match.','invalid_connection')
            try:
                with self._db(value['id']) as db:
                    if db is None: value.update(status='not-imported',objects=0,conflicts=0)
                    else:
                        metadata={r[0]:json.loads(r[1]) for r in db.execute('SELECT key,value FROM metadata')}
                        value.update(metadata)
                        value['objects']=db.execute('SELECT COUNT(*) FROM objects WHERE tombstone=0').fetchone()[0]
                        value['conflicts']=db.execute("SELECT COUNT(*) FROM conflicts WHERE resolved=0").fetchone()[0]
            except (OfflineError,sqlite3.Error): value['status']='unavailable'
            value['incremental_mode']='inventory-and-change-copy'
            result.append(value)
        return result

    def _validate_connection(self, record):
        if not isinstance(record,dict) or set(record)-{'id','label','provider','remote','enabled','interval_hours','on_login','bandwidth_mib','expected_revision'}:
            raise OfflineError('Unexpected connection fields.','invalid_connection')
        connection_id=identifier(record.get('id'))
        if connection_id.startswith('photos-'): raise OfflineError('photos-* IDs belong to photo archive importers.','reserved_connection')
        if len(connection_id)>58: raise OfflineError('Connection IDs are limited to 58 characters.','invalid_connection')
        provider=record.get('provider')
        if not isinstance(provider,str) or provider not in self.registry: raise OfflineError('Unsupported packaged provider.','unknown_provider')
        label=record.get('label','')
        remote=record.get('remote','')
        if not isinstance(label,str) or not label.strip() or len(label)>160 or not isinstance(remote,str) or len(remote)>2048 or not REMOTE_RE.fullmatch(remote) or '..' in PurePosixPath(remote.split(':',1)[1]).parts or '\\' in remote:
            raise OfflineError('Provide a label and configured remote:path.','invalid_connection')
        if any(type(record.get(k,False)) is not bool for k in ('enabled','on_login')):
            raise OfflineError('Schedule controls must be boolean.','invalid_connection')
        interval=record.get('interval_hours',24); bandwidth=record.get('bandwidth_mib',0)
        if type(interval) is not int or not 1<=interval<=8760 or type(bandwidth) is not int or not 0<=bandwidth<=1024:
            raise OfflineError('Invalid interval or bandwidth limit.','invalid_connection')
        value={'id':connection_id,'label':label.strip(),'provider':provider,'remote':remote,'enabled':record.get('enabled',False),'interval_hours':interval,'on_login':record.get('on_login',False),'bandwidth_mib':bandwidth}
        return value

    def save_connection(self, record):
        value=self._validate_connection(record); connection_id=value['id']
        try:
            previous=self._connection(connection_id)
            if any(previous[k]!=value[k] for k in ('provider','remote')):
                raise OfflineError('Create a new connection ID when changing provider or source scope; existing files are preserved.','scope_changed')
        except OfflineError as exc:
            if exc.code!='not_found': raise
            if len(self.state.list_records('connection',limit=1000))>=1000:
                raise OfflineError('Connection limit reached; review existing connection scopes.','connection_limit')
        saved=self.state.put_record('connection',connection_id,value,expected_revision=record.get('expected_revision'))
        with self.storage.lock(), self._db(connection_id,True): pass
        return {**value,'revision':saved['revision']}

    @contextlib.contextmanager
    def _db(self, connection_id, write=False):
        identifier(connection_id); self.storage.validate()
        path=self.storage.safe_path(f'apps/cloud/instances/{connection_id}/state.sqlite')
        if not path.exists() and path.parent.exists():
            raise OfflineError('The connection database is missing; existing data was not reset.','database_missing')
        if not path.exists() and not write:
            yield None; return
        if write:
            if not AppPlatform(self.storage).status()['ready']: raise OfflineError('Prepare application data first.','layout_required')
            for name in ('files','versions','staging','exports'):
                self.storage.safe_path(f'apps/cloud/instances/{connection_id}/{name}').mkdir(mode=0o700,parents=True,exist_ok=True)
        fresh=not path.exists()
        path=database_path(self.storage,f'apps/cloud/instances/{connection_id}/state.sqlite',create=fresh and write)
        db=sqlite3.connect(path if write else path.as_uri()+'?mode=ro',uri=not write,timeout=5); db.row_factory=sqlite3.Row
        try:
            db.execute('PRAGMA trusted_schema=OFF')
            db.enable_load_extension(False); db.execute('PRAGMA temp_store=MEMORY')
            if fresh:
                db.execute('PRAGMA journal_mode=DELETE'); db.execute('PRAGMA synchronous=EXTRA')
                db.execute(f'PRAGMA application_id={DATABASE_ID}'); db.execute('PRAGMA user_version=1')
                db.executescript('CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE objects(object_key TEXT PRIMARY KEY,variant TEXT NOT NULL,remote_id TEXT NOT NULL,remote_path TEXT NOT NULL,remote_signature TEXT NOT NULL,source TEXT NOT NULL,local_path TEXT NOT NULL,local_sha256 TEXT NOT NULL,local_bytes INTEGER NOT NULL,last_seen TEXT NOT NULL,tombstone INTEGER NOT NULL DEFAULT 0,local_override INTEGER NOT NULL DEFAULT 0); CREATE TABLE transfers(object_key TEXT PRIMARY KEY,record TEXT NOT NULL); CREATE TABLE conflicts(conflict_id TEXT PRIMARY KEY,object_key TEXT NOT NULL,record TEXT NOT NULL,resolved INTEGER NOT NULL DEFAULT 0);')
                db.execute('INSERT INTO metadata VALUES(?,?)',('owner',json.dumps('offlinewerk.cloud.connection.v1')))
                db.execute('INSERT INTO metadata VALUES(?,?)',('connection_id',json.dumps(connection_id)))
                db.execute('INSERT INTO metadata VALUES(?,?)',('status',json.dumps('not-imported'))); db.commit()
            if db.execute('PRAGMA application_id').fetchone()[0]!=DATABASE_ID or db.execute('PRAGMA user_version').fetchone()[0]!=1:
                raise OfflineError('The connection database is incompatible.','schema_incompatible')
            owner=db.execute("SELECT value FROM metadata WHERE key='connection_id'").fetchone()
            if owner is None or json.loads(owner[0])!=connection_id:
                raise OfflineError('The connection database belongs to another instance.','database_owner')
            if db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()[0]:
                raise OfflineError('Unexpected executable database schema objects.','database_incompatible')
            if write: db.execute('PRAGMA synchronous=EXTRA'); db.execute('BEGIN IMMEDIATE')
            yield db
            self.storage.validate()
            if write: db.commit()
        except BaseException:
            if db.in_transaction: db.rollback()
            raise
        finally: db.close()

    def _config(self, connection, text):
        if not isinstance(text,str) or len(text.encode())>MAX_CONFIG_BYTES: raise OfflineError('Invalid rclone configuration size.','invalid_config')
        parser=configparser.ConfigParser(interpolation=None,strict=True)
        try: parser.read_string(text)
        except configparser.Error as exc: raise OfflineError('The selected rclone configuration is invalid.','invalid_config') from exc
        name=connection['remote'].split(':',1)[0]
        spec=self.registry[connection['provider']]
        if parser.defaults() or name not in parser or parser[name].get('type')!=spec['backend']:
            raise OfflineError('The selected remote must use the expected provider backend.','invalid_config')
        section=dict(parser[name])
        if set(section)-set(spec['config_keys']): raise OfflineError('This remote contains unreviewed configuration options; create a minimal supported remote.','unsupported_config')
        policy=spec['endpoint_policy']
        if policy=='oauth':
            try: token=json.loads(section.get('token',''))
            except ValueError as exc: raise OfflineError('Complete provider authorization before importing this configuration.','authorization_required') from exc
            if not isinstance(token,dict) or not any(isinstance(token.get(k),str) and token[k] for k in ('access_token','refresh_token')):
                raise OfflineError('The configuration has no usable OAuth token.','authorization_required')
        if policy in ('https','s3-https'):
            endpoint=section.get('url') if policy=='https' else section.get('endpoint','')
            if endpoint or policy=='https':
                parsed=urllib.parse.urlsplit(endpoint)
                if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
                    raise OfflineError('Use an HTTPS endpoint without embedded credentials.','unsafe_endpoint')
        if policy=='ssh-host-key':
            hosts=section.get('known_hosts_file','')
            try: rel=Path(hosts).relative_to(self.storage.root) if Path(hosts).is_absolute() else Path(relative_path(hosts))
            except ValueError as exc: raise OfflineError('Use a verified known_hosts file on the managed HDD.','host_key_required') from exc
            checked=self.storage.safe_path(str(rel))
            if not checked.is_file() or checked.stat().st_size>1024**2: raise OfflineError('A verified SSH known_hosts file is required.','host_key_required')
            # rclone's fixed cwd is the registered data root, so this survives
            # rebinding the same HDD on a second host at a different mount path.
            section['known_hosts_file']=str(rel)
            for unsafe in ('key_file','ssh','key_use_agent','md5sum_command','sha1sum_command','shell_type'):
                if unsafe in section: raise OfflineError('External SSH keys, agents and commands are not supported by this connector.','unsupported_config')
        if spec['backend']=='s3' and section.get('env_auth','false').lower() not in {'false','0',''}:
            raise OfflineError('Use explicit encrypted-vault S3 credentials, not host environment credentials.','unsupported_config')
        if policy=='lan-smb' and not section.get('host'): raise OfflineError('Specify the selected NAS host.','unsafe_endpoint')
        if spec['backend']=='drive':
            scope=section.get('scope','')
            if scope not in ('drive.readonly','https://www.googleapis.com/auth/drive.readonly'):
                raise OfflineError('Configure the Google Drive read-only scope.','read_scope_required')
        if connection['provider']=='nextcloud' and section.get('vendor')!='nextcloud':
            raise OfflineError('Use the Nextcloud WebDAV vendor.','invalid_config')
        if connection['provider']=='synology' and section.get('vendor','other')!='other':
            raise OfflineError('Use the generic WebDAV vendor for Synology.','invalid_config')
        clean=configparser.ConfigParser(interpolation=None)
        clean[name]=section
        buffer=io.StringIO(); clean.write(buffer)
        return buffer.getvalue()

    def import_config(self, connection_id, config_text):
        with self.jobs.worker_lease():
            return self._import_config(connection_id,config_text)

    def _import_config(self, connection_id, config_text):
        connection=self._connection(connection_id)
        clean=self._config(connection,config_text)
        self.vault.put('cloud-'+connection_id,clean)
        with self.storage.lock(),self._db(connection_id,True) as db:
            db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',('configuration_present','true'))
            db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',('status',json.dumps('configured-unverified')))
        return {'ok':True,'id':connection_id,'credentials':'encrypted-vault'}

    def configure(self, connection_id):
        with self.jobs.worker_lease():
            return self._configure(connection_id)

    def _configure(self, connection_id):
        connection=self._connection(connection_id)
        secret='cloud-'+connection_id
        try: self.vault.get(secret)
        except OfflineError as exc:
            if exc.code!='secret_missing': raise
            name=connection['remote'].split(':',1)[0]
            seed=f'[{name}]\ntype = {self.registry[connection["provider"]]["backend"]}\n'
            if connection['provider']=='drive': seed+='scope = drive.readonly\n'
            self.vault.put(secret,seed)
        with self.vault.secret_file(secret,persist_changes=False) as config:
            self.runner.run(['setup',connection['remote'].split(':',1)[0],connection['provider']],config=config,interactive=True)
            receipt=config.parent/'setup-result.json'
            try:
                if receipt.is_symlink() or receipt.stat().st_size>1024: raise ValueError('receipt')
                result=json.loads(receipt.read_text())
                if result!={'complete':True,'remote':connection['remote'].split(':',1)[0],'provider':connection['provider']}: raise ValueError('receipt')
            except (OSError,ValueError) as exc:
                raise OfflineError('The setup assistant did not complete; the previous configuration is preserved.','setup_incomplete') from exc
            clean=self._config(connection,config.read_text())
        return self._import_config(connection_id,clean)

    def enqueue(self, connection_id):
        self._connection(connection_id)
        return self.jobs.enqueue('cloud-sync',connection_id,{'mode':'inventory-and-change-copy'})

    def _flags(self, connection):
        flags=['--retries','2','--low-level-retries','2','--transfers','1','--checkers','2','--contimeout','15s','--timeout','1m','--log-level','ERROR','--stats','0']
        if connection['bandwidth_mib']: flags+=['--bwlimit',str(connection['bandwidth_mib'])+'M']
        if self.registry[connection['provider']]['backend']=='sftp': flags+=['--sftp-disable-hashcheck']
        return flags

    def _list(self, connection, config, flags, guard):
        response=self.runner.run(['lsjson',connection['remote'],'--recursive','--files-only','--hash','--original',*self._flags(connection),*flags],config=config,guard=guard)
        try: rows=json.loads(response['output'])
        except (ValueError,UnicodeDecodeError) as exc: raise OfflineError('The source inventory could not be decoded.','inventory_invalid') from exc
        if not isinstance(rows,list) or len(rows)>MAX_OBJECTS: raise OfflineError('The selected source exceeds the bounded inventory size.','inventory_limit')
        result=[]
        for row in rows:
            if not isinstance(row,dict) or row.get('IsDir'): continue
            path=relative_path(row.get('Path'))
            if type(row.get('Size')) is not int or row['Size'] < -1 or row['Size']>MAX_FILE_BYTES: raise OfflineError('Invalid source object size.','inventory_invalid')
            remote_id=row.get('OrigID') or row.get('ID') or 'path:'+path
            if not isinstance(remote_id,str) or len(remote_id)>2048: raise OfflineError('Invalid source object identity.','inventory_invalid')
            hashes=row.get('Hashes') or {}
            if not isinstance(hashes,dict) or len(hashes)>32 or any(not isinstance(k,str) or not isinstance(v,str) or len(k)>64 or len(v)>256 for k,v in hashes.items()):
                raise OfflineError('Invalid source hash metadata.','inventory_invalid')
            result.append({'remote_id':remote_id,'remote_path':path,'size':row['Size'],'mtime':str(row.get('ModTime',''))[:128],'mime':str(row.get('MimeType',''))[:256],'hashes':hashes})
        return result

    @staticmethod
    def _signature(item):
        return hashlib.sha256(json.dumps({k:item[k] for k in ('remote_id','remote_path','size','mtime','mime','hashes')},sort_keys=True,separators=(',',':')).encode()).hexdigest()

    def _inventory(self, connection, config, guard):
        plans=[]; exceptions=[]
        if connection['provider']=='drive':
            original=self._list(connection,config,['--drive-show-all-gdocs'],guard)
            native={i['remote_id']:i for i in original if i['mime'].startswith('application/vnd.google-apps.')}
            ordinary=[i for i in original if i['remote_id'] not in native]
            variants={}
            for variant,formats in [('editable','docx,xlsx,pptx'),('pdf','pdf')]:
                rows=self._list(connection,config,['--drive-export-formats',formats],guard)
                mapping={}
                for item in rows:
                    if item['remote_id'] in mapping: exceptions.append({'object':item['remote_id'],'reason':'duplicate_remote_id','variant':variant})
                    mapping[item['remote_id']]=item
                variants[variant]=(mapping,['--drive-export-formats',formats])
            for item in ordinary: plans.append(self._plan(item,'originals',['--drive-skip-gdocs']))
            for remote_id,item in native.items():
                if item['mime'] not in GOOGLE_DOCUMENTS:
                    exceptions.append({'object':remote_id,'path':item['remote_path'],'reason':'unsupported_google_object'}); continue
                for variant,(mapping,flags) in variants.items():
                    exported=mapping.get(remote_id)
                    expected='.pdf' if variant=='pdf' else GOOGLE_DOCUMENTS[item['mime']]
                    if not exported or not exported['remote_path'].lower().endswith(expected):
                        exceptions.append({'object':remote_id,'path':item['remote_path'],'reason':'missing_export_variant','variant':variant}); continue
                    export=dict(exported); export['source_mime']=item['mime']; export['source_signature']=self._signature(item)
                    plans.append(self._plan(export,'exports/'+variant,flags))
        else:
            flags=['--onedrive-expose-onenote-files'] if connection['provider']=='onedrive' else []
            original=self._list(connection,config,flags,guard)
            for item in original:
                if 'onenote' in item['mime'].lower() or item['mime']=='application/vnd.google-apps.shortcut' or connection['provider']=='onedrive' and item['remote_path'].lower().endswith(('.one','.onetoc2')):
                    exceptions.append({'object':item['remote_id'],'path':item['remote_path'],'reason':'unsupported_offline_object'}); continue
                plans.append(self._plan(item,'originals',[]))
        duplicate_ids=set(); original_ids=set()
        for item in original:
            if item['remote_id'] in original_ids: duplicate_ids.add(item['remote_id'])
            original_ids.add(item['remote_id'])
        exceptions.extend({'object':key,'reason':'duplicate_remote_id'} for key in sorted(duplicate_ids))
        seen=set(); accepted=[]
        for item in plans:
            if item['source']['remote_id'] in duplicate_ids: continue
            if item['local_path'] in seen:
                exceptions.append({'object':item['source']['remote_id'],'path':item['local_path'],'reason':'destination_collision'}); continue
            seen.add(item['local_path']); accepted.append(item)
        source_signature=hashlib.sha256(json.dumps(sorted((i['remote_id'],self._signature(i)) for i in original),separators=(',',':')).encode()).hexdigest()
        return sorted(accepted,key=lambda item:item['object_key']),exceptions,source_signature

    def _plan(self, item, variant, flags):
        key=hashlib.sha256((variant+'\0'+item['remote_id']).encode()).hexdigest()
        signature=hashlib.sha256((self._signature(item)+item.get('source_signature','')).encode()).hexdigest()
        return {'object_key':key,'variant':variant,'source':item,'remote_signature':signature,'local_path':variant+'/'+item['remote_path'],'flags':flags}

    def _guard(self, job):
        self.storage.validate()
        if not self.vault.status()['unlocked']: raise OfflineError('Unlock the vault to continue.','vault_locked')
        now=time.monotonic()
        if now-self._guard_checked.get(job['id'],0)>=0.25:
            if self.jobs.get(job['id'])['state']=='paused': raise OfflineError('The job was paused.','job_paused')
            self._guard_checked[job['id']]=now

    def _checkpoint(self, stage):
        """Filesystem/SQLite failure-injection boundary; never external code."""

    @staticmethod
    def _finish_transfer(db, transfer):
        db.execute('DELETE FROM transfers WHERE object_key=?',(transfer['plan']['object_key'],))
        if transfer.get('resolution_conflict'):
            db.execute('UPDATE conflicts SET resolved=1 WHERE conflict_id=?',(transfer['resolution_conflict'],))

    def _path(self, connection_id, area, relative):
        relative_path(relative)
        return self.storage.safe_path(f'apps/cloud/instances/{connection_id}/{area}/{relative}')

    def _db_record(self, db, plan, run_id, local_hash, local_size, override=0, remote_hash=None):
        source={**plan['source'],'verified_sha256':remote_hash or local_hash}
        db.execute('INSERT INTO objects VALUES(?,?,?,?,?,?,?,?,?,?,0,?) ON CONFLICT(object_key) DO UPDATE SET variant=excluded.variant,remote_id=excluded.remote_id,remote_path=excluded.remote_path,remote_signature=excluded.remote_signature,source=excluded.source,local_path=excluded.local_path,local_sha256=excluded.local_sha256,local_bytes=excluded.local_bytes,last_seen=excluded.last_seen,tombstone=0,local_override=excluded.local_override',(plan['object_key'],plan['variant'],source['remote_id'],source['remote_path'],plan['remote_signature'],json.dumps(source),plan['local_path'],local_hash,local_size,run_id,override))

    def _commit_transfer(self, connection_id, transfer):
        plan=transfer['plan']; dest=self._path(connection_id,'files',plan['local_path'])
        staged=self._path(connection_id,'staging',transfer['staged'])
        history=self._path(connection_id,'versions',transfer['history'])
        new_hash,new_size=transfer['sha256'],transfer['bytes']
        with self.storage.lock(), self._db(connection_id,True) as db:
            current=db.execute('SELECT * FROM objects WHERE object_key=?',(plan['object_key'],)).fetchone()
            if current and current['remote_signature']!=transfer.get('previous_signature') and current['remote_signature']!=plan['remote_signature']:
                raise OfflineError('A newer object version already committed.','stale_transfer')
            if dest.exists():
                actual_hash,actual_size=file_digest(dest,self.storage.validate)
                if actual_hash==new_hash and actual_size==new_size:
                    self._db_record(db,plan,transfer['run_id'],new_hash,new_size)
                    self._finish_transfer(db,transfer); return 'copied'
                if actual_hash!=transfer.get('previous_hash'):
                    conflict=self._path(connection_id,'versions','conflicts/'+transfer['artifact_id']+'/'+plan['local_path'])
                    conflict.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                    if staged.exists():
                        if file_digest(staged,self.storage.validate)!=(new_hash,new_size): raise OfflineError('Staged bytes changed before conflict preservation.','transfer_integrity')
                        if conflict.exists():
                            if file_digest(conflict,self.storage.validate)!=(new_hash,new_size): raise OfflineError('Retained conflict bytes already differ.','history_conflict')
                        else:
                            os.replace(staged,conflict); fsync_directory(conflict.parent); fsync_directory(staged.parent)
                    elif not conflict.exists(): raise OfflineError('The staged conflict copy is missing.','transfer_incomplete')
                    if file_digest(conflict,self.storage.validate)!=(new_hash,new_size): raise OfflineError('The retained conflict copy changed.','transfer_integrity')
                    record={**transfer,'remote_copy':str(conflict.relative_to(self.storage.root)),'local_sha256':actual_hash,'reason':'local_edit_or_unmanaged_destination'}
                    record.pop('resolution_conflict',None)
                    db.execute('INSERT OR REPLACE INTO conflicts VALUES(?,?,?,0)',(plan['object_key'],plan['object_key'],json.dumps(record)))
                    db.execute('DELETE FROM transfers WHERE object_key=?',(plan['object_key'],)); return 'conflict'
            if not staged.exists(): raise OfflineError('The verified transfer staging file is missing.','transfer_incomplete')
            if file_digest(staged,self.storage.validate)!=(new_hash,new_size): raise OfflineError('Staged bytes changed before commit.','transfer_integrity')
            dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            if dest.exists():
                history.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                if history.exists(): raise OfflineError('The history destination already exists.','history_conflict')
                os.replace(dest,history); fsync_directory(history.parent)
                self._checkpoint('previous-preserved')
            self.storage.validate(); os.replace(staged,dest); fsync_directory(dest.parent)
            self._checkpoint('destination-replaced')
            self._db_record(db,plan,transfer['run_id'],new_hash,new_size)
            self._finish_transfer(db,transfer)
            return 'copied'

    def _recover_transfers(self, connection_id):
        with self._db(connection_id) as db:
            pending=[json.loads(r[0]) for r in db.execute('SELECT record FROM transfers')]
        for transfer in pending: self._commit_transfer(connection_id,transfer)

    def _verify_export(self, path, variant):
        if variant=='exports/pdf':
            with path.open('rb') as handle:
                if handle.read(5)!=b'%PDF-': raise OfflineError('The PDF export is not a PDF file.','export_invalid')
        elif variant=='exports/editable':
            try:
                with zipfile.ZipFile(path) as archive:
                    names=set(archive.namelist())
                    if '[Content_Types].xml' not in names or not any(name.startswith(('word/','xl/','ppt/')) for name in names): raise ValueError('Office container')
            except (ValueError,zipfile.BadZipFile) as exc: raise OfflineError('The editable export is not a valid Office container.','export_invalid') from exc

    def _transfer(self, connection, plan, config, job):
        connection_id=connection['id']; guard=lambda:self._guard(job)
        with self._db(connection_id) as db:
            previous=db.execute('SELECT * FROM objects WHERE object_key=?',(plan['object_key'],)).fetchone()
        dest=self._path(connection_id,'files',plan['local_path'])
        previous_hash=previous['local_sha256'] if previous and not previous['local_override'] else None
        remote=connection['remote'].rstrip('/')+'/'+plan['source']['remote_path']
        if previous and previous['remote_signature']==plan['remote_signature'] and dest.exists():
            actual=file_digest(dest,guard)
            if actual==(previous['local_sha256'],previous['local_bytes']):
                # Plain WebDAV and some NAS backends have neither useful hashes
                # nor change times. Re-read those bytes even with equal metadata.
                trustworthy_hash=any(value for key,value in plan['source']['hashes'].items() if key.lower() in {'md5','sha-1','sha1','sha-256','sha256','dropboxhash','quickxorhash'})
                same_source=True
                if plan['variant']=='originals' and not trustworthy_hash:
                    remote_check=self.runner.run(['cat',remote,*self._flags(connection),*plan['flags']],config=config,guard=guard,hash_output=True,maximum=MAX_FILE_BYTES)
                    same_source=remote_check['sha256']==json.loads(previous['source']).get('verified_sha256')
                if same_source:
                    with self.storage.lock(),self._db(connection_id,True) as db:
                        db.execute('UPDATE objects SET last_seen=?,tombstone=0 WHERE object_key=?',(job['id'],plan['object_key']))
                    return 'local_override' if previous['local_override'] else 'unchanged'
        size=plan['source']['size']; self.storage.ensure_space(max(16*1024**2,size))
        artifact_id=uuid.uuid4().hex
        staged_name=job['id']+'/'+artifact_id+'/'+plan['object_key']+'.download'
        staged=self._path(connection_id,'staging',staged_name)
        staged.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.runner.run(['copyto',remote,str(staged),'--ignore-times',*self._flags(connection),*plan['flags']],config=config,guard=guard,maximum=1024**2)
        local_hash,local_size=file_digest(staged,guard)
        if size>=0 and local_size!=size: raise OfflineError('Downloaded file length differs from the inventory.','transfer_integrity')
        if plan['variant'].startswith('exports/'):
            self._verify_export(staged,plan['variant'])
        else:
            remote_check=self.runner.run(['cat',remote,*self._flags(connection),*plan['flags']],config=config,guard=guard,hash_output=True,maximum=MAX_FILE_BYTES)
            if (remote_check['sha256'],remote_check['bytes'])!=(local_hash,local_size): raise OfflineError('A second source read did not match the local copy.','transfer_integrity')
        with staged.open('rb') as handle: os.fsync(handle.fileno())
        fsync_directory(staged.parent)
        transfer={'plan':plan,'run_id':job['id'],'artifact_id':artifact_id,'staged':staged_name,'history':'history/'+artifact_id+'/'+plan['local_path'],'sha256':local_hash,'bytes':local_size,'previous_hash':previous_hash,'previous_signature':previous['remote_signature'] if previous else None}
        with self.storage.lock(),self._db(connection_id,True) as db:
            db.execute('INSERT OR REPLACE INTO transfers VALUES(?,?)',(plan['object_key'],json.dumps(transfer)))
        self._checkpoint('transfer-prepared')
        return self._commit_transfer(connection_id,transfer)

    def _run_connection(self, connection, job):
        connection_id=connection['id']; guard=lambda:self._guard(job)
        with self.storage.lock(),self._db(connection_id,True) as db:
            for key,value in {'status':'running','last_attempt_at':stamp(),'last_attempt_epoch':time.time()}.items():
                db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',(key,json.dumps(value)))
        self._recover_transfers(connection_id)
        results={'copied':0,'unchanged':0,'conflict':0,'local_override':0,'exceptions':[],'deleted_remotely':0,'scope':'selected-visible-tree','incremental_mode':'inventory-and-change-copy','provider_snapshot':False}
        caught=None
        # Catch inside the lease so refreshed tokens are encrypted even on a failed job.
        with self.vault.secret_file('cloud-'+connection_id,persist_changes=True) as config:
            try:
                # Revalidate portable references after every rebind or unlock.
                # In particular, do not let an SSH known_hosts path become a
                # symlink between setup and a later scheduled run.
                clean=self._config(connection,config.read_text())
                config.write_text(clean)
                plans,exceptions,before=self._inventory(connection,config,guard)
                results['exceptions'].extend(exceptions)
                for index,plan in enumerate(plans):
                    guard()
                    try: results[self._transfer(connection,plan,config,job)]+=1
                    except OfflineError as exc:
                        if exc.code in {'source_offline','authorization_required','vault_locked','job_paused','volume_missing','wrong_volume','volume_changed','insufficient_space'}: raise
                        results['exceptions'].append({'object':plan['source']['remote_id'],'path':plan['source']['remote_path'],'variant':plan['variant'],'reason':exc.code})
                    self.jobs.set(job['id'],'running',checkpoint={'completed':index+1,'total':len(plans),'copied':results['copied'],'exceptions':len(results['exceptions'])})
                after_plans,after_exceptions,after=self._inventory(connection,config,guard)
                if before!=after or [(p['object_key'],p['remote_signature']) for p in plans]!=[(p['object_key'],p['remote_signature']) for p in after_plans]:
                    results['exceptions'].append({'reason':'source_changed_during_import'})
                elif not after_exceptions:
                    seen={p['object_key'] for p in plans}
                    with self.storage.lock(),self._db(connection_id,True) as db:
                        for row in db.execute('SELECT object_key,tombstone FROM objects').fetchall():
                            if row['object_key'] not in seen and not row['tombstone']:
                                db.execute('UPDATE objects SET tombstone=1 WHERE object_key=?',(row['object_key'],)); results['deleted_remotely']+=1
                with self._db(connection_id) as db:
                    results['unresolved_conflicts']=db.execute('SELECT COUNT(*) FROM conflicts WHERE resolved=0').fetchone()[0]
                complete=not results['exceptions'] and not results['conflict'] and not results['local_override'] and not results['unresolved_conflicts']
                results.update(ok=complete,status='verified' if complete else 'incomplete',objects_observed=len(plans),completed_at=stamp(),verification='ordinary files compared to a second streamed source read; Google variants structurally checked with stable source observations')
            except BaseException as exc:
                caught=exc
        if caught: raise caught
        # Persist only bounded detailed exceptions; all counts remain explicit.
        total_exceptions=len(results['exceptions'])
        results['exception_count']=total_exceptions
        bounded=[]; budget=32768; shortened=False
        for item in results['exceptions'][:60]:
            limited={key:str(value)[:220] for key,value in item.items()}
            shortened=shortened or limited!=item
            length=len(json.dumps(limited))
            if length>budget: break
            budget-=length; bounded.append(limited)
        results['exceptions']=bounded
        results['exceptions_truncated']=total_exceptions>len(bounded) or shortened
        with self.storage.lock(),self._db(connection_id,True) as db:
            for key,value in {'status':results['status'],'last_result':results,'last_error_code':None,'last_attempt_at':results['completed_at'],'last_attempt_epoch':time.time()}.items(): db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',(key,json.dumps(value)))
            if results['ok']:
                db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',('last_verified_at',json.dumps(results['completed_at'])))
                db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',('last_verified_epoch',json.dumps(time.time())))
            export=self.storage.safe_path(f'apps/cloud/instances/{connection_id}/exports/last-run.json')
            self.storage.atomic_json(export,results)
        return results

    def run_pending(self, limit=1):
        if type(limit) is not int or not 1<=limit<=10: raise OfflineError('Invalid worker limit.','invalid_request')
        outcomes=[]
        with self.jobs.worker_lease():
            self.jobs.recover_running()
            for _ in range(limit):
                job=self.jobs.claim()
                if not job: break
                try:
                    if not self.vault.status()['unlocked']: raise OfflineError('Unlock the vault before cloud work.','vault_locked')
                    result=self._run_connection(self._connection(job['target']),job)
                    outcomes.append(self.jobs.set(job['id'],result['status'],result=result))
                except (OfflineError,OSError,sqlite3.Error,subprocess.SubprocessError) as exc:
                    code=getattr(exc,'code','cloud_failed')
                    state='paused' if code=='job_paused' else 'blocked-auth' if code in {'vault_locked','secret_missing','authorization_required'} else 'offline' if code in {'source_offline','source_timeout'} else 'blocked-disk' if code in {'volume_missing','wrong_volume','volume_changed','volume_unavailable','volume_identity'} else 'insufficient-space' if code=='insufficient_space' else 'failed'
                    try:
                        if self.jobs.get(job['id'])['state']=='paused': state='paused'; code='job_paused'
                        with self.storage.lock(),self._db(job['target'],True) as db:
                            for key,value in {'status':state,'last_error_code':code,'last_attempt_at':stamp(),'last_attempt_epoch':time.time()}.items():
                                db.execute('INSERT OR REPLACE INTO metadata VALUES(?,?)',(key,json.dumps(value)))
                        outcomes.append(self.jobs.set(job['id'],state,error_code=code,retry_after=min(3600,300*job['attempts']) if state=='offline' else 0))
                    except (OfflineError,OSError):
                        self.vault.lock(); outcomes.append({'id':job['id'],'target':job['target'],'state':'blocked-disk','error_code':code,'persisted':False})
                        break
        return {'ok':all(i['state']=='verified' for i in outcomes),'jobs':outcomes}

    def reconcile(self, on_login=False):
        if type(on_login) is not bool: raise OfflineError('on_login must be boolean.','invalid_request')
        due=[]
        for connection in self.connections():
            if not connection['enabled']: continue
            job=self.jobs.active_for('cloud-sync',connection['id'])
            if not job:
                if not (on_login and connection['on_login'] or time.time()-connection.get('last_attempt_epoch',0)>=connection['interval_hours']*3600): continue
                job=self.enqueue(connection['id'])
            if job['state']=='blocked-auth' and self.vault.status()['unlocked'] and job.get('error_code') in {'vault_locked','secret_missing'}:
                try: self.vault.get('cloud-'+connection['id'])
                except OfflineError: pass
                else: job=self.jobs.resume(job['id'])
            if job['state'] in {'queued','offline','interrupted','blocked-disk'} and job['attempts']<3 and job['next_retry_at']<=time.time():
                due.append(job['id'])
        return {'ok':True,'queued':due,'vault_unlocked':self.vault.status()['unlocked'],'requires_login_session':True}

    def conflicts(self, connection_id):
        self._connection(connection_id)
        with self._db(connection_id) as db:
            return [{'id':r['conflict_id'],**json.loads(r['record'])} for r in db.execute('SELECT * FROM conflicts WHERE resolved=0')]

    def resolve_conflict(self, connection_id, conflict_id, choice):
        self._connection(connection_id)
        with self.jobs.worker_lease():
            self._recover_transfers(connection_id)
            return self._resolve_conflict(connection_id,conflict_id,choice)

    def _resolve_conflict(self, connection_id, conflict_id, choice):
        self._connection(connection_id)
        if choice not in {'keep-local','accept-remote'}: raise OfflineError('Choose which version to keep active.','invalid_request')
        with self.storage.lock(),self._db(connection_id,True) as db:
            row=db.execute('SELECT * FROM conflicts WHERE conflict_id=? AND resolved=0',(conflict_id,)).fetchone()
            if not row: raise OfflineError('Conflict not found.','not_found')
            record=json.loads(row['record']); plan=record['plan']
            dest=self._path(connection_id,'files',plan['local_path'])
            local_hash,local_size=file_digest(dest,self.storage.validate)
            if local_hash!=record['local_sha256']: raise OfflineError('The local file changed again; run another import before resolving.','revision_conflict')
            if choice=='accept-remote':
                remote=self.storage.safe_path(record['remote_copy'])
                if file_digest(remote,self.storage.validate)!=(record['sha256'],record['bytes']): raise OfflineError('The retained remote version failed verification.','transfer_integrity')
                self.storage.ensure_space(record['bytes'])
                run_id=uuid.uuid4().hex
                staged_name=run_id+'/'+plan['object_key']+'.resolution'
                staged=self._path(connection_id,'staging',staged_name)
                staged.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                with remote.open('rb') as source, staged.open('xb') as target:
                    while data:=source.read(1024**2):
                        self.storage.validate(); target.write(data)
                    target.flush(); os.fsync(target.fileno())
                fsync_directory(staged.parent)
                previous=db.execute('SELECT remote_signature FROM objects WHERE object_key=?',(plan['object_key'],)).fetchone()
                transfer={**record,'run_id':run_id,'artifact_id':run_id,'staged':staged_name,'history':'local-edits/'+run_id+'/'+plan['local_path'],'previous_hash':local_hash,'previous_signature':previous[0] if previous else None,'resolution_conflict':conflict_id}
                db.execute('INSERT OR REPLACE INTO transfers VALUES(?,?)',(plan['object_key'],json.dumps(transfer)))
            else:
                self._db_record(db,plan,record['run_id'],local_hash,local_size,override=1,remote_hash=record['sha256'])
                db.execute('UPDATE conflicts SET resolved=1 WHERE conflict_id=?',(conflict_id,))
        if choice=='accept-remote':
            self._checkpoint('resolution-prepared')
            result=self._commit_transfer(connection_id,transfer)
            if result=='conflict': return {'ok':False,'choice':choice,'history_preserved':True,'error_code':'revision_conflict'}
        return {'ok':True,'choice':choice,'history_preserved':True}
