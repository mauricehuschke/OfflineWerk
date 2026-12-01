"""Bounded, resumable import of explicitly selected Google Photos export sets.

Archives are data, never extracted with extract/extractall or opened as code.
Originals are content-addressed; untrusted metadata lives outside public files/.
"""
from __future__ import annotations

import bz2
import contextlib
from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import sqlite3
import stat
import struct
import tarfile
import zipfile
import zlib

from .errors import OfflineError
from .platform import AppPlatform
from .storage import fsync_directory, identifier

DATABASE_ID = 0x4F575048
SCHEMA_VERSION = 1
_ACTIVE_RUNS = set()
CHUNK = 1024 * 1024
MEDIA_SUFFIXES = {'.jpg','.jpeg','.png','.gif','.webp','.heic','.heif','.avif','.tif','.tiff','.bmp','.dng','.cr2','.cr3','.nef','.arw','.raw','.mp4','.mov','.m4v','.mkv','.avi','.mts','.m2ts','.webm','.3gp'}


@dataclass(frozen=True)
class ImportLimits:
    members: int = 250000
    member_bytes: int = 32 * 1024**3
    total_bytes: int = 2 * 1024**4
    metadata_bytes: int = 2 * 1024**2
    ratio: int = 1000
    path_bytes: int = 1024
    depth: int = 32
    directory_bytes: int = 64 * 1024**2


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _path(name, limits):
    if not isinstance(name,str) or not name or '\\' in name or '\0' in name or name.startswith('/') or re.match(r'^[A-Za-z]:',name):
        raise OfflineError('Unsafe archive member path.','unsafe_archive')
    while name.startswith('./'):name=name[2:]
    parts=name.rstrip('/').split('/')
    if any(part in ('','..','.') for part in parts) or any(any(ord(c)<32 for c in part) for part in parts):
        raise OfflineError('Unsafe archive member path.','unsafe_archive')
    try:encoded=name.encode('utf-8')
    except UnicodeEncodeError as exc:raise OfflineError('Invalid archive path encoding.','unsafe_archive') from exc
    if len(parts)>limits.depth or len(encoded)>limits.path_bytes:
        raise OfflineError('Archive path exceeds limits.','archive_limit')
    return '/'.join(parts)


def _stat(path):
    info=path.stat()
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def _hash(handle,check):
    digest=hashlib.sha256();size=0
    while block:=handle.read(CHUNK):
        check();digest.update(block);size+=len(block)
    return digest.hexdigest(),size


def _zip_directory(handle,limits):
    """Bound the central directory before ZipFile allocates its entry objects."""
    handle.seek(0,2);length=handle.tell()
    handle.seek(max(0,length-65557));tail=handle.read(65557)
    offset=tail.rfind(b'PK\x05\x06')
    if offset<0 or len(tail)-offset<22:
        raise OfflineError('ZIP end record is missing.','archive_corrupt')
    signature,disk,cd_disk,on_disk,count,cd_size,cd_offset,comment=struct.unpack('<4s4H2LH',tail[offset:offset+22])
    if disk or cd_disk or on_disk!=count or offset+22+comment!=len(tail):
        raise OfflineError('Split ZIP containers or trailing bytes are unsupported.','archive_corrupt')
    if count==65535 or cd_size==0xffffffff or cd_offset==0xffffffff:
        absolute=length-len(tail)+offset
        if absolute<20:
            raise OfflineError('Invalid ZIP64 directory.','archive_corrupt')
        handle.seek(absolute-20);locator=handle.read(20)
        sig,start_disk,z64_offset,total_disks=struct.unpack('<4sLQL',locator)
        if sig!=b'PK\x06\x07' or start_disk or total_disks!=1:
            raise OfflineError('Invalid ZIP64 locator.','archive_corrupt')
        handle.seek(z64_offset);record=handle.read(56)
        if len(record)!=56:
            raise OfflineError('Truncated ZIP64 directory.','archive_corrupt')
        sig,record_length,_,_,disk,cd_disk,on_disk,count,cd_size,cd_offset=struct.unpack('<4sQ2H2L4Q',record)
        if sig!=b'PK\x06\x06' or not 44<=record_length<=1024 or disk or cd_disk or on_disk!=count:
            raise OfflineError('Invalid ZIP64 directory.','archive_corrupt')
    if count>limits.members or cd_size>limits.directory_bytes or cd_offset+cd_size>length:
        raise OfflineError('ZIP directory exceeds limits.','archive_limit')
    handle.seek(0)


class _BudgetReader:
    def __init__(self,stream,raw,limits,check):
        self.stream,self.raw,self.limits,self.check=stream,raw,limits,check
        self.count=0
    def read(self,size):
        self.check()
        if size<0 or size>CHUNK:
            raise OfflineError('Unbounded archive read refused.','archive_limit')
        data=self.stream.read(size);self.count+=len(data)
        if self.count>self.limits.total_bytes+self.limits.directory_bytes or self.count>max(1024**2,self.raw.tell()*self.limits.ratio):
            raise OfflineError('Compressed archive expansion exceeds limits.','archive_limit')
        return data


def _exact(stream,size):
    pieces=[]
    while size:
        block=stream.read(min(CHUNK,size))
        if not block:
            raise OfflineError('Truncated archive member.','archive_corrupt')
        pieces.append(block);size-=len(block)
    return b''.join(pieces)


class _MemberReader:
    def __init__(self,stream,size):
        self.stream,self.remaining=stream,size
    def read(self,size):
        if not self.remaining:return b''
        data=self.stream.read(min(size,self.remaining))
        if not data:raise OfflineError('Truncated TAR member.','archive_corrupt')
        self.remaining-=len(data)
        return data


def _pax(data):
    result={};offset=0
    while offset<len(data):
        separator=data.find(b' ',offset)
        if separator<0 or separator-offset>12:
            raise OfflineError('Invalid PAX metadata.','archive_corrupt')
        try:length=int(data[offset:separator])
        except ValueError as exc:raise OfflineError('Invalid PAX length.','archive_corrupt') from exc
        if length<=separator-offset+2 or offset+length>len(data) or data[offset+length-1:offset+length]!=b'\n':
            raise OfflineError('Invalid PAX record.','archive_corrupt')
        record=data[separator+1:offset+length-1]
        if b'=' not in record:raise OfflineError('Invalid PAX field.','archive_corrupt')
        key,value=record.split(b'=',1)
        try:result[key.decode('utf-8')]=value.decode('utf-8')
        except UnicodeDecodeError as exc:raise OfflineError('Invalid PAX encoding.','archive_corrupt') from exc
        offset+=length
    if any(key.startswith('GNU.sparse') for key in result):
        raise OfflineError('Sparse TAR members are unsupported.','unsafe_archive')
    return result


def _tar_members(handle,suffix,limits,check):
    compressor=gzip.GzipFile if suffix in ('.tgz','.tar.gz') else bz2.BZ2File if suffix=='.tar.bz2' else None
    stream=gzip.GzipFile(fileobj=handle,mode='rb') if compressor is gzip.GzipFile else compressor(handle,mode='rb') if compressor else handle
    reader=_BudgetReader(stream,handle,limits,check)
    pending,global_pax,long_name={}, {},None
    header_count,metadata_total=0,0
    try:
        while True:
            block=_exact(reader,512)
            if block==b'\0'*512:
                if pending or long_name:raise OfflineError('Dangling TAR metadata.','archive_corrupt')
                if _exact(reader,512)!=b'\0'*512:
                    raise OfflineError('Invalid TAR end marker.','archive_corrupt')
                trailing=0
                while chunk:=reader.read(CHUNK):
                    trailing+=len(chunk)
                    if any(chunk) or trailing>1024**2:
                        raise OfflineError('Unexpected TAR trailing data.','archive_corrupt')
                return
            header_count+=1
            if header_count>limits.members*3:raise OfflineError('TAR header count exceeds limits.','archive_limit')
            try:item=tarfile.TarInfo.frombuf(block,'utf-8','surrogateescape')
            except (tarfile.TarError,ValueError) as exc:raise OfflineError('Invalid TAR header.','archive_corrupt') from exc
            if item.type in (tarfile.XHDTYPE,tarfile.XGLTYPE,tarfile.GNUTYPE_LONGNAME):
                if item.size<0 or item.size>min(limits.metadata_bytes,65536):
                    raise OfflineError('TAR metadata exceeds limits.','archive_limit')
                metadata_total+=item.size
                if metadata_total>limits.directory_bytes:raise OfflineError('TAR metadata total exceeds limits.','archive_limit')
                raw=_exact(reader,item.size);_exact(reader,(-item.size)%512)
                if item.type==tarfile.GNUTYPE_LONGNAME:
                    long_name=raw.rstrip(b'\0').decode('utf-8','surrogateescape')
                else:
                    parsed=_pax(raw)
                    if 'size' in parsed:
                        try:declared=int(parsed['size'])
                        except ValueError as exc:raise OfflineError('Invalid PAX size.','archive_corrupt') from exc
                        if not 0<=declared<=limits.member_bytes:raise OfflineError('PAX member size exceeds limits.','archive_limit')
                    if item.type==tarfile.XGLTYPE:global_pax.update(parsed)
                    else:pending.update(parsed)
                continue
            metadata={**global_pax,**pending};pending={}
            if item.type not in (tarfile.REGTYPE,tarfile.AREGTYPE,tarfile.DIRTYPE):
                raise OfflineError('TAR links, devices and special files are refused.','unsafe_archive')
            raw_name=metadata.get('path',long_name or item.name);long_name=None
            if item.isdir() and raw_name.rstrip('/') in ('.',''):
                if item.size:raise OfflineError('Invalid TAR root directory.','unsafe_archive')
                continue
            name=_path(raw_name,limits)
            try:size=int(metadata.get('size',item.size));mtime=float(metadata.get('mtime',item.mtime))
            except (ValueError,TypeError) as exc:raise OfflineError('Invalid TAR size or time.','archive_corrupt') from exc
            if size<0 or size>limits.member_bytes or not math.isfinite(mtime):
                raise OfflineError('TAR member exceeds limits.','archive_limit')
            if item.isdir():
                if size:raise OfflineError('Directory contains unexpected data.','unsafe_archive')
                continue
            member=_MemberReader(reader,size)
            yield {'name':name,'size':size,'mtime':mtime,'archive_metadata':{'mtime':mtime,'pax':metadata}},member
            if member.remaining:raise OfflineError('Archive member was not fully consumed.','archive_corrupt')
            _exact(reader,(-size)%512)
    finally:
        if compressor:stream.close()


def _members(handle,path,limits,check):
    lower=path.name.lower()
    if lower.endswith('.zip'):
        _zip_directory(handle,limits)
        with zipfile.ZipFile(handle) as archive:
            for item in archive.infolist():
                check();name=_path(item.filename,limits)
                kind=(item.external_attr>>16)&0o170000
                if item.flag_bits&1 or kind not in (0,stat.S_IFREG,stat.S_IFDIR):
                    raise OfflineError('Encrypted ZIP members, links and special files are refused.','unsafe_archive')
                if item.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED,zipfile.ZIP_BZIP2):
                    raise OfflineError('Unsupported ZIP compression method.','unsupported_archive')
                if item.is_dir():continue
                if item.file_size>limits.member_bytes or item.file_size>max(1024**2,item.compress_size*limits.ratio):
                    raise OfflineError('ZIP member expansion exceeds limits.','archive_limit')
                try:mtime=datetime(*item.date_time,tzinfo=timezone.utc).timestamp()
                except ValueError:mtime=None
                with archive.open(item) as source:
                    yield {'name':name,'size':item.file_size,'mtime':mtime,'archive_metadata':{'zip_local_datetime':list(item.date_time),'timezone':'unspecified'}},source
        return
    suffix=next((x for x in ('.tar.gz','.tar.bz2','.tgz','.tar') if lower.endswith(x)),None)
    if not suffix:raise OfflineError('Supported exports: ZIP, TAR, TGZ, TAR.GZ, TAR.BZ2.','unsupported_archive')
    yield from _tar_members(handle,suffix,limits,check)


def _archives(values,expected_parts):
    if not isinstance(values,list) or not 1<=len(values)<=1000:
        raise OfflineError('Choose between one and 1000 archive parts.','invalid_request')
    if expected_parts is not None and (type(expected_parts) is not int or not 1<=expected_parts<=1000):
        raise OfflineError('Expected part count must be between 1 and 1000.','invalid_request')
    result=[];parts=set()
    for value in values:
        if isinstance(value,str):
            path=Path(value);match=re.search(r'-(\d{3,5})\.(?:zip|tgz|tar(?:\.gz|\.bz2|\.xz)?)$',path.name,re.I)
            part=int(match[1]) if match else 1 if len(values)==1 else None
        elif isinstance(value,dict) and set(value)=={'path','part'} and isinstance(value['path'],str):
            path=Path(value['path']);part=value['part']
        else:raise OfflineError('Each archive needs a path and part number.','invalid_request')
        if type(part) is not int or not 1<=part<=1000 or part in parts or expected_parts is not None and part>expected_parts:
            raise OfflineError('Archive part numbers are missing, duplicated or outside the declared set.','invalid_request')
        if not path.is_absolute() or path!=path.resolve() or not path.is_file() or path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
            raise OfflineError('Select existing absolute archive paths without symbolic links.','unsafe_path')
        parts.add(part);result.append({'path':path,'part':part,'bytes':path.stat().st_size})
    return sorted(result,key=lambda x:x['part'])


class PhotoImporter:
    def __init__(self,storage,instance_id='photos-default',*,limits=None):
        identifier(instance_id)
        if not instance_id.startswith('photos-') or len(instance_id)<=7:
            raise OfflineError('Photo import instances use the reserved photos- prefix.','invalid_id')
        self.storage,self.instance_id,self.limits=storage,instance_id,limits or ImportLimits()
        self.relative='apps/cloud/instances/'+instance_id

    def _file(self,path=''):
        return self.storage.safe_path(self.relative+('/'+path if path else ''))

    def _connect(self,create=False):
        self.storage.validate()
        if not AppPlatform(self.storage).status()['ready']:
            raise OfflineError('Prepare application data before importing photos.','migration_required')
        path=self._file('state.sqlite')
        existed=path.is_file()
        if not existed and not create:raise OfflineError('Photo importer is not initialized.','not_found')
        if create:
            for part in ('files','metadata/objects','staging'):
                self._file(part).mkdir(mode=0o700,parents=True,exist_ok=True)
        for suffix in ('','-journal','-wal','-shm'):
            item=self._file('state.sqlite'+suffix)
            if item.exists() and (not item.is_file() or item.stat().st_nlink!=1):
                raise OfflineError('Unsafe importer database path.','unsafe_path')
        db=sqlite3.connect(path.as_uri()+('?mode=rw' if create else '?mode=ro') if existed else path,uri=existed,timeout=5)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA temp_store=MEMORY');db.execute('PRAGMA foreign_keys=ON')
        try:
            if not existed:
                db.execute('PRAGMA journal_mode=DELETE');db.execute('PRAGMA synchronous=EXTRA')
                db.executescript('''
                CREATE TABLE exports(id TEXT PRIMARY KEY,mode TEXT NOT NULL,scope TEXT NOT NULL,expected_parts INTEGER,complete_export INTEGER NOT NULL,previous_id TEXT,status TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
                CREATE TABLE runs(id TEXT PRIMARY KEY,export_id TEXT NOT NULL,status TEXT NOT NULL,started_at TEXT NOT NULL,finished_at TEXT,error_code TEXT);
                CREATE TABLE parts(export_id TEXT NOT NULL,number INTEGER NOT NULL,sha256 TEXT NOT NULL,bytes INTEGER NOT NULL,name TEXT NOT NULL,completed INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(export_id,number));
                CREATE TABLE objects(sha256 TEXT PRIMARY KEY,path TEXT NOT NULL UNIQUE,bytes INTEGER NOT NULL,kind TEXT NOT NULL,display_name TEXT NOT NULL,created_at TEXT NOT NULL);
                CREATE TABLE entries(export_id TEXT NOT NULL,part INTEGER NOT NULL,member TEXT NOT NULL,sha256 TEXT NOT NULL,kind TEXT NOT NULL,archive_metadata TEXT NOT NULL,PRIMARY KEY(export_id,part,member));
                CREATE TABLE metadata(sha256 TEXT PRIMARY KEY,payload TEXT NOT NULL,status TEXT NOT NULL);
                CREATE TABLE links(export_id TEXT NOT NULL,member TEXT NOT NULL,sidecar_sha TEXT NOT NULL,media_sha TEXT,status TEXT NOT NULL,taken_at INTEGER,PRIMARY KEY(export_id,member,sidecar_sha));
                CREATE TABLE conflicts(id INTEGER PRIMARY KEY,sha256 TEXT NOT NULL,preserved_path TEXT NOT NULL,found_at TEXT NOT NULL,UNIQUE(sha256,preserved_path));
                CREATE INDEX entries_export_kind ON entries(export_id,kind);
                CREATE INDEX entries_export_member ON entries(export_id,member,kind);
                ''')
                db.execute(f'PRAGMA application_id={DATABASE_ID}');db.execute(f'PRAGMA user_version={SCHEMA_VERSION}');db.commit();os.chmod(path,0o600)
            elif db.execute('PRAGMA application_id').fetchone()[0]!=DATABASE_ID or db.execute('PRAGMA user_version').fetchone()[0]!=SCHEMA_VERSION:
                raise OfflineError('This database belongs to another connector or schema version.','database_incompatible')
            if create:db.execute('PRAGMA synchronous=EXTRA')
            return db
        except Exception:
            db.close();raise

    def plan(self,archives,expected_parts=None):
        self.storage.validate()
        values=_archives(archives,expected_parts)
        return {'instance_id':self.instance_id,'parts':[{'path':str(x['path']),'part':x['part'],'archive_bytes':x['bytes']} for x in values],
                'expected_parts':expected_parts,'part_count_known':expected_parts is not None,
                'provided_parts':[x['part'] for x in values],'archives_are_preserved':True,'unpacked_size':'checked while importing',
                'coverage':'not-yet-verified','limits':self.limits.__dict__}

    def _commit(self,db):
        self.storage.validate();db.commit()

    def _store(self,db,member,source,stage,check):
        suffix=PurePosixPath(member['name']).suffix.lower()
        kind='media' if suffix in MEDIA_SUFFIXES else 'json' if suffix=='.json' else 'index' if PurePosixPath(member['name']).name in ('archive_browser.html','index.html') else 'unsupported'
        self.storage.ensure_space(member['size'])
        pending=stage/('member-'+secrets.token_hex(12))
        digest=hashlib.sha256();size=0
        try:
            with open(pending,'xb') as target:
                while block:=source.read(CHUNK):
                    check();size+=len(block)
                    if size>member['size'] or size>self.limits.member_bytes:raise OfflineError('Archive member length exceeds its declaration.','archive_corrupt')
                    digest.update(block);target.write(block)
                target.flush();os.fsync(target.fileno())
            if size!=member['size']:raise OfflineError('Archive member length does not match.','archive_corrupt')
            digest=digest.hexdigest()
            row=db.execute('SELECT * FROM objects WHERE sha256=?',(digest,)).fetchone()
            if row:
                if row['kind']!=kind:raise OfflineError('Identical bytes appear with incompatible file kinds.','ambiguous_content')
                existing=self._file(row['path']);valid=False
                if existing.is_file() and existing.stat().st_size==size:
                    with open(existing,'rb') as current:valid=_hash(current,check)[0]==digest
                if valid:
                    pending.unlink();return digest,row['kind']
                db.execute('INSERT OR IGNORE INTO conflicts(sha256,preserved_path,found_at) VALUES (?,?,?)',(digest,row['path'],_now()))
            basename=PurePosixPath(member['name']).name
            safe=re.sub(r'[^A-Za-z0-9._-]+','_',basename)[:120] or 'item'
            directory='files' if kind=='media' else 'metadata/objects'
            relative=f'{directory}/{digest[:2]}/{digest}--{safe}'
            target=self._file(relative);adopt=False
            if target.is_file() and target.stat().st_size==size:
                with open(target,'rb') as current:adopt=_hash(current,check)[0]==digest
            if target.exists() and not adopt:
                db.execute('INSERT OR IGNORE INTO conflicts(sha256,preserved_path,found_at) VALUES (?,?,?)',(digest,relative,_now()))
                relative=f'{directory}/{digest[:2]}/{digest}--copy-{secrets.token_hex(6)}--{safe}'
                target=self._file(relative)
            target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            check()
            if adopt:pending.unlink()
            else:os.rename(pending,target)
            os.chmod(target,0o600)
            if member['mtime'] is not None:
                with contextlib.suppress(ValueError,OSError,OverflowError):os.utime(target,(member['mtime'],member['mtime']))
            fsync_directory(target.parent)
            db.execute('INSERT INTO objects VALUES (?,?,?,?,?,?) ON CONFLICT(sha256) DO UPDATE SET path=excluded.path',
                       (digest,relative,size,kind,basename,_now()))
            if kind=='json':
                parsed,status={},'oversize'
                if size<=self.limits.metadata_bytes:
                    try:
                        parsed=json.loads(target.read_text(encoding='utf-8'))
                        if not isinstance(parsed,dict):raise ValueError('object expected')
                        status='media' if any(key in parsed for key in ('photoTakenTime','creationTime','googlePhotosOrigin')) or '.supplemental-' in basename or suffix=='.json' and PurePosixPath(basename[:-5]).suffix.lower() in MEDIA_SUFFIXES else 'album' if 'albumData' in parsed or basename=='metadata.json' and 'title' in parsed else 'unsupported'
                    except (ValueError,UnicodeDecodeError):status='invalid'
                db.execute('INSERT OR REPLACE INTO metadata VALUES (?,?,?)',(digest,json.dumps(parsed,ensure_ascii=False),status))
            return digest,kind
        finally:
            with contextlib.suppress(FileNotFoundError):pending.unlink()

    def _reconcile(self,db,export_id):
        db.execute('DELETE FROM links WHERE export_id=?',(export_id,))
        # Iterate metadata one item at a time; large exports need no in-RAM media index.
        rows=db.execute("SELECT e.member,e.sha256 FROM entries e JOIN parts p ON p.export_id=e.export_id AND p.number=e.part WHERE e.export_id=? AND p.completed=1 AND e.kind='json'",(export_id,))
        for row in rows:
            meta=db.execute('SELECT * FROM metadata WHERE sha256=?',(row['sha256'],)).fetchone()
            if not meta or meta['status']=='album':continue
            if meta['status']!='media':
                db.execute('INSERT OR REPLACE INTO links VALUES (?,?,?,?,?,?)',(export_id,row['member'],row['sha256'],None,'unsupported_metadata',None));continue
            payload=json.loads(meta['payload']);member=PurePosixPath(row['member']);base=member.name
            ordered=[]
            for ending in ('.supplemental-metadata.json','.json'):
                if base.endswith(ending):
                    candidate=base[:-len(ending)];ordered.append(candidate)
                    match=re.fullmatch(r'(.+)(\.[^.]+)\((\d+)\)',candidate)
                    if match:ordered.append(f'{match[1]}({match[3]}){match[2]}')
            # Exact sidecar filename (including numbered variants) precedes title.
            if isinstance(payload.get('title'),str):ordered.append(payload['title'])
            matched=set()
            for candidate in ordered:
                if '/' not in candidate and '\\' not in candidate:
                    matched={item[0] for item in db.execute("SELECT DISTINCT e.sha256 FROM entries e JOIN parts p ON p.export_id=e.export_id AND p.number=e.part WHERE e.export_id=? AND e.member=? AND e.kind='media' AND p.completed=1 LIMIT 2",(export_id,str(member.parent/candidate)))}
                    if matched:break
            status='linked' if len(matched)==1 else 'ambiguous_sidecar' if matched else 'orphan_sidecar'
            timestamp=None
            try:
                value=payload.get('photoTakenTime',{}).get('timestamp')
                if value is not None:
                    timestamp=int(value)
                    if not -2208988800<=timestamp<=7258118400:raise ValueError('range')
            except (TypeError,ValueError,AttributeError):status='invalid_timestamp';timestamp=None
            db.execute('INSERT OR REPLACE INTO links VALUES (?,?,?,?,?,?)',(export_id,row['member'],row['sha256'],next(iter(matched)) if len(matched)==1 else None,status,timestamp))

    def _coverage(self,db,export_id,visiting=None):
        visiting=set() if visiting is None else set(visiting)
        if export_id in visiting:return {'status':'incomplete','issues':['predecessor_cycle'],'missing_parts':[]}
        if len(visiting)>=128:return {'status':'incomplete','issues':['predecessor_chain_limit'],'missing_parts':[]}
        visiting.add(export_id)
        row=db.execute('SELECT * FROM exports WHERE id=?',(export_id,)).fetchone()
        if not row:return {'status':'incomplete','issues':['missing_predecessor'],'missing_parts':[]}
        present=[x[0] for x in db.execute('SELECT number FROM parts WHERE export_id=? AND completed=1 ORDER BY number',(export_id,))]
        missing=[x for x in range(1,(row['expected_parts'] or 0)+1) if x not in present]
        issues=[]
        if row['expected_parts'] is None:issues.append('unknown_part_count')
        if missing:issues.append('missing_parts')
        if not row['complete_export']:issues.append('export_scope_unconfirmed')
        current_status=row['status']
        if current_status=='running' and (str(self._file('state.sqlite')),export_id) not in _ACTIVE_RUNS:current_status='interrupted'
        if current_status in ('running','interrupted','cancelled','failed'):issues.append('import_'+current_status)
        unsupported=db.execute("SELECT COUNT(*) FROM entries WHERE export_id=? AND kind='unsupported'",(export_id,)).fetchone()[0]
        unresolved=db.execute("SELECT COUNT(*) FROM links WHERE export_id=? AND status!='linked'",(export_id,)).fetchone()[0]
        missing_metadata=db.execute("SELECT COUNT(DISTINCT e.sha256) FROM entries e JOIN parts p ON p.export_id=e.export_id AND p.number=e.part WHERE e.export_id=? AND e.kind='media' AND p.completed=1 AND NOT EXISTS (SELECT 1 FROM links l WHERE l.export_id=e.export_id AND l.media_sha=e.sha256 AND l.status='linked')",(export_id,)).fetchone()[0]
        if missing_metadata:issues.append('missing_sidecars')
        if unsupported:issues.append('unsupported_files')
        if unresolved:issues.append('unresolved_metadata')
        if row['mode']=='incremental':
            if not row['previous_id']:issues.append('missing_predecessor')
            else:
                previous=self._coverage(db,row['previous_id'],visiting)
                if previous['status']!='verified-declared-export':issues.append('predecessor_incomplete')
                previous_row=db.execute('SELECT scope FROM exports WHERE id=?',(row['previous_id'],)).fetchone()
                if previous_row and previous_row['scope']!=row['scope']:issues.append('scope_changed')
        return {'status':'incomplete' if issues else 'verified-declared-export','issues':issues,'missing_parts':missing,'verified_parts':present,
                'unsupported_files':unsupported,'unresolved_metadata':unresolved,'media_without_sidecars':missing_metadata,'scope':row['scope'],'mode':row['mode'],
                'complete_account_proven':False,'deletion_policy':'retain-local-originals'}

    def import_archives(self,archives,export_id,expected_parts=None,*,mode='baseline',scope='full-library',complete_export=False,previous_export_id=None,cancel=None):
        identifier(export_id)
        if mode not in ('baseline','incremental') or scope not in ('full-library','selected-albums') or type(complete_export) is not bool:
            raise OfflineError('Invalid export declaration.','invalid_request')
        if previous_export_id is not None:identifier(previous_export_id)
        if previous_export_id==export_id:raise OfflineError('An export cannot precede itself.','invalid_request')
        values=_archives(archives,expected_parts)
        def check():
            self.storage.validate()
            if cancel is not None and (cancel.is_set() if hasattr(cancel,'is_set') else cancel()):
                raise OfflineError('Photo import cancelled; completed data is retained.','cancelled')
        with self.storage.lock(),contextlib.closing(self._connect(create=True)) as db:
            check()
            run_id='import-'+secrets.token_hex(16)
            old=db.execute('SELECT * FROM exports WHERE id=?',(export_id,)).fetchone()
            if old and (old['mode']!=mode or old['scope']!=scope or old['previous_id'] not in (None,previous_export_id)
                        or old['expected_parts'] is not None and (expected_parts is None or expected_parts<old['expected_parts'])):
                raise OfflineError('Existing export identity/declaration cannot be silently replaced.','export_conflict')
            db.execute("UPDATE runs SET status='interrupted',finished_at=?,error_code='interrupted' WHERE status='running'",(_now(),))
            db.execute("UPDATE exports SET status='interrupted' WHERE status='running'")
            db.execute('INSERT INTO exports VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET expected_parts=excluded.expected_parts,complete_export=excluded.complete_export,previous_id=excluded.previous_id,status=excluded.status,updated_at=excluded.updated_at',
                       (export_id,mode,scope,expected_parts,int(complete_export),previous_export_id,'running',_now(),_now()))
            db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?)',(run_id,export_id,'running',_now(),None,None));self._commit(db)
            stage=self._file('staging/'+run_id);stage.mkdir(mode=0o700)
            total,members=0,0
            active_key=(str(self._file('state.sqlite')),export_id)
            _ACTIVE_RUNS.add(active_key)
            try:
                for part in values:
                    check();before=_stat(part['path'])
                    fd=os.open(part['path'],os.O_RDONLY|os.O_NOFOLLOW)
                    with os.fdopen(fd,'rb') as handle:
                        if (os.fstat(handle.fileno()).st_dev,os.fstat(handle.fileno()).st_ino)!=before[:2]:raise OfflineError('Archive was replaced.','source_changed')
                        digest,length=_hash(handle,check);handle.seek(0)
                        known=db.execute('SELECT * FROM parts WHERE export_id=? AND number=?',(export_id,part['part'])).fetchone()
                        if db.execute('SELECT 1 FROM parts WHERE export_id=? AND number!=? AND sha256=?',(export_id,part['part'],digest)).fetchone():raise OfflineError('The same archive was selected as different parts.','duplicate_archive')
                        if known and known['sha256']!=digest:raise OfflineError('An existing part has different bytes; use a new export ID.','export_part_changed')
                        db.execute('INSERT OR IGNORE INTO parts VALUES (?,?,?,?,?,0)',(export_id,part['part'],digest,length,part['path'].name));self._commit(db)
                        names=set()
                        for member,source in _members(handle,part['path'],self.limits,check):
                            members+=1;total+=member['size']
                            if members>self.limits.members or total>self.limits.total_bytes:raise OfflineError('Import-set extraction limits exceeded.','archive_limit')
                            if member['name'] in names:raise OfflineError('Duplicate member path inside one archive.','unsafe_archive')
                            names.add(member['name'])
                            content,kind=self._store(db,member,source,stage,check)
                            db.execute('INSERT OR REPLACE INTO entries VALUES (?,?,?,?,?,?)',(export_id,part['part'],member['name'],content,kind,json.dumps(member['archive_metadata'],ensure_ascii=False)))
                            self._commit(db)
                        if _stat(part['path'])!=before:raise OfflineError('Archive changed during import.','source_changed')
                    db.execute('UPDATE parts SET completed=1 WHERE export_id=? AND number=?',(export_id,part['part']));self._commit(db)
                self._reconcile(db,export_id)
                db.execute("UPDATE exports SET status='processed',updated_at=? WHERE id=?",(_now(),export_id))
                db.execute("UPDATE runs SET status='processed',finished_at=? WHERE id=?",(_now(),run_id));self._commit(db)
                coverage=self._coverage(db,export_id)
                return {'ok':True,'run_id':run_id,'export_id':export_id,'instance_id':self.instance_id,'members_checked':members,'bytes_checked':total,'coverage':coverage}
            except (OfflineError,OSError,ValueError,zipfile.BadZipFile,RuntimeError,EOFError,sqlite3.Error,zlib.error) as exc:
                with contextlib.suppress(sqlite3.Error):db.rollback()
                code=exc.code if isinstance(exc,OfflineError) else 'archive_corrupt'
                with contextlib.suppress(OfflineError,OSError,sqlite3.Error):
                    self.storage.validate();self._reconcile(db,export_id)
                    state='cancelled' if code=='cancelled' else 'failed'
                    db.execute('UPDATE exports SET status=?,updated_at=? WHERE id=?',(state,_now(),export_id))
                    db.execute('UPDATE runs SET status=?,finished_at=?,error_code=? WHERE id=?',(state,_now(),code,run_id));self._commit(db)
                if isinstance(exc,OfflineError):raise
                raise OfflineError('Archive import failed; completed originals remain available.',code) from exc
            finally:
                _ACTIVE_RUNS.discard(active_key)
                # Only this run's flat staging files are removed, never originals.
                with contextlib.suppress(OfflineError,OSError):
                    self.storage.validate()
                    for pending in stage.iterdir():
                        if pending.is_file() and not pending.is_symlink():pending.unlink()
                    stage.rmdir()

    def status(self):
        self.storage.validate()
        if not self._file('state.sqlite').exists():return {'instance_id':self.instance_id,'initialized':False,'exports':[],'media_count':0,'complete_account_proven':False}
        with contextlib.closing(self._connect()) as db:
            exports=[]
            for row in db.execute('SELECT * FROM exports ORDER BY created_at DESC'):
                exports.append({**dict(row),'coverage':self._coverage(db,row['id'])})
            runs=[dict(row) for row in db.execute('SELECT * FROM runs ORDER BY started_at DESC LIMIT 20')]
            return {'instance_id':self.instance_id,'initialized':True,'exports':exports,'runs':runs,
                    'media_count':db.execute("SELECT COUNT(*) FROM objects WHERE kind='media'").fetchone()[0],
                    'preserved_local_edits':db.execute('SELECT COUNT(*) FROM conflicts').fetchone()[0],'complete_account_proven':False}

    def media(self,limit=100,offset=0):
        if type(limit) is not int or not 1<=limit<=1000 or type(offset) is not int or offset<0:raise OfflineError('Invalid media page.','invalid_request')
        with contextlib.closing(self._connect()) as db:
            result=[]
            for row in db.execute("SELECT * FROM objects WHERE kind='media' ORDER BY created_at,sha256 LIMIT ? OFFSET ?",(limit,offset)):
                item=dict(row);item['path']=self.relative+'/'+item['path']
                item['taken_at']=[x[0] for x in db.execute("SELECT DISTINCT taken_at FROM links WHERE media_sha=? AND status='linked' AND taken_at IS NOT NULL",(row['sha256'],))]
                result.append(item)
            self.storage.validate();return result
