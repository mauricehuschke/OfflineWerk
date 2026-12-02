"""Real ZIP/TAR/SQLite imports with bounded adversarial archives and recovery."""
import io
import json
from pathlib import Path
import sqlite3
import stat
import tarfile
from types import SimpleNamespace
from unittest import mock
import zipfile

from offlinewerk.errors import OfflineError
from offlinewerk import import_http
from offlinewerk.photo_import import PhotoImporter, ImportLimits, DATABASE_ID
from offlinewerk.platform import AppPlatform
from test_storage import VolumeFixture

ROOT='Takeout/Google Photos/Photos from 2026/'


def sidecar(name='photo.jpg',timestamp='1700000000'):
    return json.dumps({'title':name,'description':'Original caption','photoTakenTime':{'timestamp':timestamp},'geoData':{'latitude':52.5,'longitude':13.4}}).encode()


class PhotoImportTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        patch=mock.patch('offlinewerk.storage.shutil.disk_usage',return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3))
        patch.start();self.addCleanup(patch.stop)
        AppPlatform(self.storage).migrate()
        self.importer=PhotoImporter(self.storage)

    def zip(self,name,entries,compression=zipfile.ZIP_STORED):
        path=self.base/name
        with zipfile.ZipFile(path,'w',compression=compression) as archive:
            for key,data in entries:archive.writestr(key,data)
        return path

    def tar(self,name,entries,mode='w:gz'):
        path=self.base/name
        with tarfile.open(path,mode,format=tarfile.PAX_FORMAT) as archive:
            for key,data in entries:
                info=tarfile.TarInfo(key);info.size=len(data);info.mtime=1700000000
                archive.addfile(info,io.BytesIO(data))
        return path

    def run_export(self,paths,export_id='baseline',**kwargs):
        return self.importer.import_archives([str(p) for p in paths],export_id,expected_parts=kwargs.pop('expected_parts',len(paths)),complete_export=kwargs.pop('complete_export',True),**kwargs)

    def complete_zip(self,name='takeout-001.zip'):
        return self.zip(name,[(ROOT+'photo.jpg',b'original photograph'),(ROOT+'photo.jpg.json',sidecar())])

    def test_multipart_missing_part_resolution_and_repeated_import_are_idempotent(self):
        one=self.zip('takeout-001.zip',[(ROOT+'photo.jpg',b'original photograph')])
        two=self.zip('takeout-002.zip',[(ROOT+'photo.jpg.json',sidecar()),('Takeout/Google Photos/Album/photo.jpg',b'original photograph')])
        first=self.run_export([one],expected_parts=2)
        self.assertEqual(first['coverage']['missing_parts'],[2])
        second=self.run_export([two],expected_parts=2)
        self.assertEqual(second['coverage']['status'],'verified-declared-export')
        self.assertFalse(second['coverage']['complete_account_proven'])
        self.assertEqual(self.importer.status()['media_count'],1)
        self.assertEqual(self.importer.media()[0]['taken_at'],[1700000000])
        files=list(self.importer._file('files').rglob('*jpg'))
        self.run_export([one,two])
        self.assertEqual(list(self.importer._file('files').rglob('*jpg')),files)
        self.assertTrue(one.is_file());self.assertTrue(two.is_file())

    def test_tar_gzip_pax_unicode_and_sidecars_are_preserved(self):
        photo='a long photograph '+('ä'*60)+'.jpg'
        path=self.tar('takeout-001.tgz',[(ROOT+photo,b'unicode photo'),(ROOT+photo+'.supplemental-metadata.json',sidecar(photo))])
        result=self.run_export([path])
        self.assertEqual(result['coverage']['status'],'verified-declared-export')
        media=self.importer.media()[0]
        self.assertEqual(media['display_name'],photo)
        self.assertEqual(self.storage.safe_path(media['path']).read_bytes(),b'unicode photo')
        self.assertEqual(self.storage.safe_path(media['path']).stat().st_mtime,1700000000)
        self.assertTrue(list(self.importer._file('metadata/objects').rglob('*.json')))

    def test_incremental_chain_keeps_old_originals_and_reports_missing_predecessor(self):
        baseline=self.complete_zip();self.run_export([baseline])
        second=self.zip('next-001.zip',[(ROOT+'new.jpg',b'new photo'),(ROOT+'new.jpg.json',sidecar('new.jpg'))])
        result=self.run_export([second],export_id='next',mode='incremental',previous_export_id='baseline')
        self.assertEqual(result['coverage']['status'],'verified-declared-export')
        self.assertEqual(self.importer.status()['media_count'],2)
        orphan=self.run_export([second],export_id='gap',mode='incremental',previous_export_id='missing-export')
        self.assertIn('predecessor_incomplete',orphan['coverage']['issues'])
        self.assertEqual(self.importer.status()['media_count'],2)

    def test_local_edits_are_preserved_and_original_is_reimported_separately(self):
        archive=self.complete_zip();self.run_export([archive])
        original=self.storage.safe_path(self.importer.media()[0]['path'])
        original.write_bytes(b'my local edit')
        self.run_export([archive])
        current=self.storage.safe_path(self.importer.media()[0]['path'])
        self.assertNotEqual(current,original)
        self.assertEqual(original.read_bytes(),b'my local edit')
        self.assertEqual(current.read_bytes(),b'original photograph')
        self.assertGreaterEqual(self.importer.status()['preserved_local_edits'],1)

    def test_unsupported_orphan_invalid_metadata_and_unconfirmed_sets_are_incomplete(self):
        path=self.zip('takeout-001.zip',[(ROOT+'photo.jpg',b'photo'),(ROOT+'orphan.jpg.json',sidecar('orphan.jpg')),(ROOT+'document.pdf',b'pdf'),(ROOT+'bad.json',b'{broken')])
        result=self.run_export([path],complete_export=False)
        for issue in ('export_scope_unconfirmed','unsupported_files','unresolved_metadata','missing_sidecars'):
            self.assertIn(issue,result['coverage']['issues'])
        self.assertEqual(len(list(self.importer._file('files').rglob('*.pdf'))),0)
        self.assertTrue(list(self.importer._file('metadata/objects').rglob('*.pdf')))

    def test_unknown_total_never_claims_export_complete(self):
        result=self.importer.import_archives([str(self.complete_zip())],'unknown',complete_export=True)
        self.assertIn('unknown_part_count',result['coverage']['issues'])

    def test_part_hash_change_duplicate_parts_and_namespace_collision_refuse(self):
        path=self.complete_zip();self.run_export([path])
        duplicate=self.base/'takeout-002.zip';duplicate.write_bytes(path.read_bytes())
        self.assert_code('duplicate_archive',self.run_export,[duplicate],expected_parts=2)
        self.zip('takeout-001.zip',[(ROOT+'photo.jpg',b'replaced')])
        self.assert_code('export_part_changed',self.run_export,[path],expected_parts=2)
        other=PhotoImporter(self.storage,'photos-other')
        other._file().mkdir(parents=True)
        with sqlite3.connect(other._file('state.sqlite')) as db:db.execute('CREATE TABLE foreign_state(id INTEGER)')
        self.assert_code('database_incompatible',other.import_archives,[str(path)],'other',1)
        self.assert_code('invalid_id',PhotoImporter,self.storage,'ordinary-cloud')

    def test_zip_traversal_absolute_paths_symlinks_and_duplicate_members_refuse(self):
        for index,name in enumerate(('../escape.jpg','/escape.jpg','C:/escape.jpg','safe/../../escape.jpg','safe\\escape.jpg')):
            path=self.zip(f'bad-{index}-001.zip',[(name,b'bad')])
            self.assert_code('unsafe_archive',self.run_export,[path],export_id=f'bad-{index}')
        symlink=self.base/'link-001.zip'
        with zipfile.ZipFile(symlink,'w') as archive:
            item=zipfile.ZipInfo(ROOT+'photo.jpg');item.create_system=3;item.external_attr=(stat.S_IFLNK|0o777)<<16
            archive.writestr(item,'/etc/passwd')
        self.assert_code('unsafe_archive',self.run_export,[symlink],export_id='links')
        duplicate=self.zip('duplicate-001.zip',[(ROOT+'same.jpg',b'one'),(ROOT+'same.jpg',b'two')])
        self.assert_code('unsafe_archive',self.run_export,[duplicate],export_id='duplicate-members')
        self.assertFalse((self.base/'escape.jpg').exists())

    def test_tar_links_devices_and_oversized_pax_are_refused_before_payload(self):
        for index,kind in enumerate((tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.CHRTYPE,tarfile.FIFOTYPE)):
            path=self.base/f'special-{index}-001.tar'
            with tarfile.open(path,'w') as archive:
                entry=tarfile.TarInfo(ROOT+'bad');entry.type=kind;entry.linkname='/etc/passwd';archive.addfile(entry)
            self.assert_code('unsafe_archive',self.run_export,[path],export_id=f'special-{index}')
        path=self.base/'pax-001.tar'
        header=tarfile.TarInfo('metadata');header.type=tarfile.XHDTYPE;header.size=2**40
        path.write_bytes(header.tobuf()+b'\0'*1024)
        self.assert_code('archive_limit',self.run_export,[path],export_id='pax-limit')

    def test_bombs_size_count_and_truncation_are_bounded(self):
        bomb=self.zip('bomb-001.zip',[(ROOT+'bomb.jpg',b'0'*(2*1024*1024))],zipfile.ZIP_DEFLATED)
        limited=PhotoImporter(self.storage,'photos-limited',limits=ImportLimits(ratio=2,member_bytes=4*1024*1024))
        self.assert_code('archive_limit',limited.import_archives,[str(bomb)],'bomb',1)
        small=PhotoImporter(self.storage,'photos-small',limits=ImportLimits(member_bytes=4))
        self.assert_code('archive_limit',small.import_archives,[str(self.complete_zip())],'large',1)
        counted=PhotoImporter(self.storage,'photos-counted',limits=ImportLimits(members=1))
        self.assert_code('archive_limit',counted.import_archives,[str(self.complete_zip())],'count',1)
        truncated=self.tar('truncated-001.tar',[(ROOT+'photo.jpg',b'a'*1000)],mode='w')
        truncated.write_bytes(truncated.read_bytes()[:700])
        self.assert_code('archive_corrupt',self.run_export,[truncated],export_id='truncated')
        zip_path=self.complete_zip('truncatedzip-001.zip');zip_path.write_bytes(zip_path.read_bytes()[:-20])
        self.assert_code('archive_corrupt',self.run_export,[zip_path],export_id='truncated-zip')

    def test_cancellation_keeps_orphaned_committed_file_and_retry_adopts_it(self):
        path=self.complete_zip()
        def cancel():return self.importer._file('files').exists() and any(self.importer._file('files').rglob('*.jpg'))
        self.assert_code('cancelled',self.importer.import_archives,[str(path)],'cancelled',1,complete_export=True,cancel=cancel)
        originals=list(self.importer._file('files').rglob('*.jpg'))
        self.assertEqual(len(originals),1)
        result=self.run_export([path],export_id='cancelled')
        self.assertEqual(result['coverage']['status'],'verified-declared-export')
        self.assertEqual(list(self.importer._file('files').rglob('*.jpg')),originals)

    def test_disk_loss_stops_without_ssd_fallback_and_resume_reports_interruption(self):
        path=self.complete_zip()
        def disconnect():
            if self.importer._file('files').exists() and any(self.importer._file('files').rglob('*.jpg')):self.missing=True
            return False
        self.assert_code('volume_missing',self.importer.import_archives,[str(path)],'disk-loss',1,complete_export=True,cancel=disconnect)
        self.missing=False
        self.assertIn('import_interrupted',self.importer.status()['exports'][0]['coverage']['issues'])
        result=self.run_export([path],export_id='disk-loss')
        self.assertEqual(result['coverage']['status'],'verified-declared-export')

    def test_sidecar_number_variants_and_same_name_different_bytes_are_explicit(self):
        path=self.zip('variant-001.zip',[(ROOT+'photo.jpg',b'photo one'),(ROOT+'photo(1).jpg',b'photo two'),(ROOT+'photo.jpg.json',sidecar()),(ROOT+'photo.jpg(1).json',sidecar())])
        result=self.run_export([path])
        self.assertEqual(result['coverage']['status'],'verified-declared-export')
        self.assertEqual(self.importer.status()['media_count'],2)
        second=self.zip('variant-002.zip',[(ROOT+'photo.jpg',b'conflicting same name')])
        changed=self.run_export([second],expected_parts=2)
        self.assertIn('unresolved_metadata',changed['coverage']['issues'])
        self.assertEqual(self.importer.status()['media_count'],3)

    def test_tar_end_marker_and_source_symlink_rejected(self):
        path=self.tar('end-001.tar',[(ROOT+'photo.jpg',b'photo')],mode='w')
        path.write_bytes(path.read_bytes()[:1024])
        self.assert_code('archive_corrupt',self.run_export,[path],export_id='no-end')
        linked=self.base/'linked-001.zip';linked.symlink_to(self.complete_zip())
        self.assert_code('unsafe_path',self.run_export,[linked],export_id='linked-source')

    def test_metadata_does_not_execute_and_database_owner_marker_is_exact(self):
        path=self.zip('meta-001.zip',[(ROOT+'photo.jpg',b'photo'),(ROOT+'photo.jpg.json',sidecar()),('archive_browser.html',b'<script>throw new Error("must not run")</script>')])
        result=self.run_export([path]);self.assertEqual(result['coverage']['status'],'verified-declared-export')
        self.assertFalse(list(self.importer._file('files').rglob('*.html')))
        with sqlite3.connect(self.importer._file('state.sqlite')) as db:self.assertEqual(db.execute('PRAGMA application_id').fetchone()[0],DATABASE_ID)

    def test_compression_without_memory_bound_and_broken_gzip_crc_are_refused(self):
        path=self.zip('lzma-001.zip',[(ROOT+'photo.jpg',b'photo')],zipfile.ZIP_LZMA)
        self.assert_code('unsupported_archive',self.run_export,[path],export_id='lzma-zip')
        xz=self.tar('xz-001.tar.xz',[(ROOT+'photo.jpg',b'photo')],mode='w:xz')
        self.assert_code('unsupported_archive',self.run_export,[xz],export_id='xz-tar')
        gzip_path=self.tar('crc-001.tgz',[(ROOT+'photo.jpg',b'photo')])
        raw=bytearray(gzip_path.read_bytes());raw[-8]^=0xff;gzip_path.write_bytes(raw)
        self.assert_code('archive_corrupt',self.run_export,[gzip_path],export_id='gzip-crc')
        self.assertEqual(self.importer.status()['exports'][0]['coverage']['status'],'incomplete')

    def test_album_metadata_is_retained_and_unknown_title_json_stays_unresolved(self):
        path=self.zip('album-001.zip',[(ROOT+'photo.jpg',b'photo'),(ROOT+'photo.jpg.json',sidecar()),(ROOT+'metadata.json',b'{"title":"My album"}')])
        self.assertEqual(self.run_export([path])['coverage']['status'],'verified-declared-export')
        other=self.zip('unknown-001.zip',[(ROOT+'unknown.json',b'{"title":"unrecognized metadata"}')])
        result=self.run_export([other],export_id='unknown-title')
        self.assertIn('unresolved_metadata',result['coverage']['issues'])

    def test_http_adapter_starts_real_import_and_clears_active_operation(self):
        replies=[]
        manager=SimpleNamespace(storage=lambda:self.storage,start_action=lambda kind,callback:callback())
        handler=SimpleNamespace(server=SimpleNamespace(manager=manager),_json=lambda code,value:replies.append((code,value)))
        body={'instance_id':'photos-default','archives':[str(self.complete_zip())],'export_id':'http-import','expected_parts':1,'complete_export':True}
        self.assertTrue(import_http.post(handler,'/api/imports/photos/run',body))
        self.assertEqual(replies[-1][0],202)
        self.assertEqual(replies[-1][1]['coverage']['status'],'verified-declared-export')
        self.assertIsNone(manager._photo_import_active)
        self.assertTrue(import_http.get(handler,'/api/imports/photos/media',{}))
        self.assertEqual(len(replies[-1][1]['media']),1)
        self.assert_code('invalid_request',import_http.get,handler,'/api/imports/photos/media',{'limit':['not-a-number']})

    def test_http_cancellation_is_bound_to_matching_import_instance(self):
        pending=[]
        manager=SimpleNamespace(storage=lambda:self.storage,start_action=lambda kind,callback:pending.append(callback) or {'running':True})
        handler=SimpleNamespace(server=SimpleNamespace(manager=manager),_json=lambda code,value:None)
        body={'archives':[str(self.complete_zip())],'export_id':'http-cancel','expected_parts':1}
        import_http.post(handler,'/api/imports/photos/run',body)
        self.assert_code('not_found',import_http.post,handler,'/api/imports/photos/cancel',{'instance_id':'photos-other'})
        import_http.post(handler,'/api/imports/photos/cancel',{})
        self.assert_code('cancelled',pending[0])
        self.assertIsNone(manager._photo_import_active)
