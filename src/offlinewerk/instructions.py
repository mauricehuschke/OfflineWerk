"""Offline instructional packs, immutable content reads and independent review gates.

Pack data never supplies executable code, external model URLs or approval keys.
Only fixed, digest-pinned original practice packs can bootstrap from the package.
"""
from __future__ import annotations

import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import os
from pathlib import Path
import re
import stat
import time
import unicodedata
from urllib.parse import urlsplit
import uuid
import zipfile
import zlib

from .components import ComponentUpdater, REPOSITORY, canonical, decode, _secure_location
from .errors import OfflineError
from .field_art import ILLUSTRATIONS
from .platform import AppPlatform, AppState
from .storage import fsync_directory, identifier

APPS = {'preparedness', 'outdoors', 'repair', 'first-aid', 'nature'}
LANGUAGES = {'en', 'de'}
LICENSES = {'MIT', 'CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0'}
REVIEW_ROLES = {'clinical', 'editorial', 'translation'}
TRUST_PATH = Path('/etc/offlinewerk/instruction-trust.json')
BUNDLED_ROOT = Path('/usr/share/offlinewerk/catalogs/instructions')
MAX_PACK = 2 * 1024**2
MAX_FILES = 32
SCENES = {
    'body-orientation': {'overview','head','trunk','arms','legs','back'},
    'shelter-frame': {'overview','frame','cover','ground'},
    'knot-overhand': {'overview','loop','crossing','ends'},
    'panorama-grid': {'front','right','back','left','up','down'},
}
# Generated from the reviewed original bilingual JSON below catalogs/instructions.
# Changing this allowlist requires an application/package update.
BUNDLED = {'guide-nature-europe': {'file': 'nature-europe.json',
                         'app_id': 'nature',
                         'version': '1.0.0',
                         'sha256': '1a790e06db85c65c05169de212cc51c1f979024fd49f4cf09d728e9226966f0f'},
 'guide-outdoors-basics': {'file': 'outdoors-basics.json',
                           'app_id': 'outdoors',
                           'version': '1.1.0',
                           'sha256': '02c9ca99900fd296f74332e78ace2c8f054fa59cb83c8e2919b92a5b5933a91d'},
 'guide-preparedness-basics': {'file': 'preparedness-basics.json',
                               'app_id': 'preparedness',
                               'version': '1.1.0',
                               'sha256': '1d640088c7e1299cd3a224de5c8948e6f07acf6490eba63fea6d29525a3feb89'},
 'guide-repair-basics': {'file': 'repair-basics.json',
                         'app_id': 'repair',
                         'version': '1.1.0',
                         'sha256': 'ffab5f8f68ce3688099796b1093e3f6830232655a0ddadd9a5c0fa4d9f61d9e2'}}
PREVIOUS_PINS = {'guide-outdoors-basics': {'1.0.0': 'ddbe81da0c51974bfcfc6b8e83f347b769d4e3eb9b31d68f8ef96201ba5a5b7f'},
 'guide-preparedness-basics': {'1.0.0': '32236512750c47372e058c111e0ae0943f40680b17d86b1e56eb6c08939afabe'},
 'guide-repair-basics': {'1.0.0': 'd5cb4ac0537e360cc392dbaf81ac36d17b12bd4876a7a2e1b9327e3de860c50e'}}


def _check_pinned_digest(component, version, digest):
    current = BUNDLED.get(component, {})
    expected = current.get('sha256') if current.get('version') == version else PREVIOUS_PINS.get(component, {}).get(version)
    if expected and expected != digest:
        fail('The immutable bundled instruction edition has different bytes.', 'artifact_integrity')


def fail(message, code='invalid_instruction_pack'):
    raise OfflineError(message, code)


def _text(value, maximum=6000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or '\0' in value:
        fail('Instruction text is missing or exceeds its bound.')
    return value


def _localized(value, maximum=6000):
    if not isinstance(value, dict) or set(value) != LANGUAGES:
        fail('Instruction text needs maintained English and German copies.')
    for text in value.values():
        _text(text, maximum)
    return value


def _https(value):
    _text(value, 2048)
    parsed = urlsplit(value)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        fail('Source and license links must be HTTPS without credentials.')
    return value


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        fail('A review date must use YYYY-MM-DD.')
    try:
        return int(datetime.strptime(value, '%Y-%m-%d').replace(tzinfo=timezone.utc).timestamp())
    except ValueError as exc:
        raise OfflineError('Invalid review date.', 'invalid_instruction_pack') from exc


def _keys(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= set(value) or set(value) - set(required) - set(optional):
        fail('Unsupported instruction fields or missing required fields.')


def _validate_pack(pack):
    _keys(pack, {'schema_version','id','app_id','version','safety_class','title','summary','license','provenance','references','review','lessons'}, {'clinical_context'})
    if type(pack['schema_version']) is not int or pack['schema_version'] != 1:
        fail('Unsupported instructional content schema.')
    identifier(pack['id'])
    if not pack['id'].startswith('guide-') or pack['app_id'] not in APPS:
        fail('Instruction packs use a registered app and guide- component ID.')
    if not isinstance(pack['version'], str) or not re.fullmatch(r'[0-9][0-9A-Za-z.+~:_-]{0,127}', pack['version']):
        fail('Invalid instruction pack version.')
    clinical = pack['app_id'] == 'first-aid'
    if pack['safety_class'] != ('clinical' if clinical else 'nonclinical'):
        fail('First-aid packs require clinical review; other packs are nonclinical.')
    if clinical:
        _keys(pack.get('clinical_context'), {'audience','jurisdiction','population','source_edition'})
        for value in pack['clinical_context'].values(): _localized(value,2000)
    elif 'clinical_context' in pack:
        fail('Nonclinical practice packs cannot declare a clinical context.')
    _localized(pack['title'], 200); _localized(pack['summary'], 1200)
    _keys(pack['license'], {'spdx','url','attribution','notice'})
    if pack['license']['spdx'] not in LICENSES:
        fail('This license is not accepted for freely redistributable instruction packs.', 'license_restricted')
    _https(pack['license']['url']); _text(pack['license']['attribution'], 2000); _text(pack['license']['notice'], 12000)
    _keys(pack['provenance'], {'kind','authors','created_at','note'})
    if pack['provenance']['kind'] not in {'original','adaptation'} or not isinstance(pack['provenance']['authors'], list) or not 1 <= len(pack['provenance']['authors']) <= 20:
        fail('Invalid instruction authorship metadata.')
    for author in pack['provenance']['authors']: _text(author, 200)
    _date(pack['provenance']['created_at']); _localized(pack['provenance']['note'], 2000)
    _keys(pack['review'], {'status','reviewed_at','review_due','note'})
    if pack['review']['status'] not in {'original-draft','awaiting-independent-approval'}:
        fail('Pack data cannot assert an authenticated approval.')
    if _date(pack['review']['review_due']) <= _date(pack['review']['reviewed_at']):
        fail('Review expiry must follow the review date.')
    _localized(pack['review']['note'], 2000)
    if not isinstance(pack['references'], list) or len(pack['references']) > 40:
        fail('Too many instruction references.')
    sources = set()
    for source in pack['references']:
        _keys(source, {'id','title','url','checked_at','use'})
        identifier(source['id']); _localized(source['title'], 300); _https(source['url']); _date(source['checked_at'])
        if source['id'] in sources or source['use'] != 'reference-only':
            fail('References must be unique and identified as reference-only.')
        sources.add(source['id'])
    if not isinstance(pack['lessons'], list) or not 1 <= len(pack['lessons']) <= 100:
        fail('A pack needs between one and 100 lessons.')
    ids = set()
    for lesson in pack['lessons']:
        _keys(lesson, {'id','title','summary','mode','safety','supplies','steps','checklist','questions','references','tags'}, {'scene_id','illustration_id'})
        if 'illustration_id' in lesson and lesson['illustration_id'] not in ILLUSTRATIONS:
            fail('Unknown packaged field illustration.')
        identifier(lesson['id'])
        if lesson['id'] in ids: fail('Duplicate lesson ID.')
        ids.add(lesson['id'])
        _localized(lesson['title'], 200); _localized(lesson['summary'], 1500); _localized(lesson['safety'], 4000)
        if lesson['mode'] not in {'learning','emergency'} or lesson['mode'] == 'emergency' and not clinical:
            fail('Only authenticated clinical packs can provide emergency procedures.')
        scene = lesson.get('scene_id')
        if scene is not None and scene not in SCENES: fail('Unknown fixed 3D scene.')
        if not isinstance(lesson['references'], list) or not set(lesson['references']) <= sources:
            fail('Unknown lesson source reference.')
        _keys(lesson['tags'], LANGUAGES)
        for tags in lesson['tags'].values():
            if not isinstance(tags, list) or len(tags) > 30: fail('Too many search tags.')
            for tag in tags: _text(tag, 80)
        for field in ('supplies','steps','checklist','questions'):
            if not isinstance(lesson[field], list) or len(lesson[field]) > 50: fail('Instruction list exceeds its bound.')
        if not lesson['steps']: fail('A lesson needs practical steps.')
        for field in ('supplies','checklist'):
            seen = set()
            for item in lesson[field]:
                _keys(item, {'id','text'}); identifier(item['id']); _localized(item['text'], 800)
                if item['id'] in seen: fail('Duplicate checklist or supply ID.')
                seen.add(item['id'])
        seen = set()
        for step in lesson['steps']:
            _keys(step, {'id','title','text'}, {'scene_step'})
            identifier(step['id']); _localized(step['title'], 200); _localized(step['text'])
            if step['id'] in seen: fail('Duplicate step ID.')
            if step.get('scene_step') and (scene is None or step['scene_step'] not in SCENES[scene]): fail('Unknown scene focus.')
            seen.add(step['id'])
        seen = set()
        for question in lesson['questions']:
            _keys(question, {'id','prompt','options','answer','explanation'})
            identifier(question['id']); _localized(question['prompt'], 1000); _localized(question['explanation'], 2000)
            if question['id'] in seen or not isinstance(question['options'], list) or not 2 <= len(question['options']) <= 5: fail('Invalid knowledge check.')
            seen.add(question['id']); options = set()
            for option in question['options']:
                _keys(option, {'id','text'}); identifier(option['id']); _localized(option['text'], 500)
                if option['id'] in options: fail('Duplicate answer option.')
                options.add(option['id'])
            if question['answer'] not in options: fail('Unknown correct answer.')
    return pack


def validate_pack(pack):
    try:
        return _validate_pack(pack)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:
        raise OfflineError('Malformed instructional content.', 'invalid_instruction_pack') from exc


def _read_file(path, maximum, check=lambda: None):
    if path != path.absolute().resolve(): fail('Instruction paths may not contain links.', 'unsafe_path')
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, 'rb') as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > maximum:
            fail('Instruction input is not a bounded private regular file.', 'unsafe_path')
        chunks = []; size = 0
        while chunk := handle.read(min(1024**2, maximum + 1 - size)):
            check(); chunks.append(chunk); size += len(chunk)
            if size > maximum: fail('Instruction input exceeds its bound.')
        after = os.fstat(handle.fileno())
    check()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns) != (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        fail('Instruction data changed while being read.', 'artifact_integrity')
    return b''.join(chunks)


def _decode(raw):
    try:
        return decode(raw)
    except (RecursionError,ValueError,TypeError) as exc:
        raise OfflineError('Malformed instruction metadata.', 'invalid_instruction_pack') from exc


def _verify_clinical_approvals(pack, digest, approvals, trust_path=TRUST_PATH, *, trust_owner=0, now=None):
    """Require three separately enrolled identities to authorize these exact bytes."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    current = int(time.time() if now is None else now)
    if current < 1704067200: fail('Correct the system clock before using clinical material.', 'clock_invalid')
    path = Path(trust_path).absolute()
    if not path.exists(): fail('Independent clinical review keys have not been enrolled.', 'clinical_review_required')
    _secure_location(path, owner=trust_owner)
    policy = _decode(_read_file(path, MAX_PACK))
    _keys(policy, {'schema_version','repository','keys','revoked_key_ids'})
    if policy['schema_version'] != 1 or policy['repository'] != REPOSITORY or not isinstance(policy['keys'], list) or len(policy['keys']) > 100:
        fail('Invalid independent-review trust policy.', 'unsafe_trust')
    if not isinstance(policy['revoked_key_ids'], list): fail('Invalid reviewer revocation policy.', 'unsafe_trust')
    if not policy['keys']: fail('Independent clinical review keys have not been enrolled.', 'clinical_review_required')
    keys = {}
    for record in policy['keys']:
        _keys(record, {'id','public_key','role','reviewer_id','components','languages'})
        identifier(record['reviewer_id'])
        if record['role'] not in REVIEW_ROLES or not isinstance(record['components'], list) or not record['components'] or not isinstance(record['languages'], list) or not set(record['languages']) <= LANGUAGES:
            fail('Invalid reviewer role or scope.', 'unsafe_trust')
        try:
            raw = base64.b64decode(record['public_key'], validate=True)
            if len(raw) != 32 or record['id'] != hashlib.sha256(raw).hexdigest() or record['id'] in keys: raise ValueError('key identity')
            keys[record['id']] = (record, Ed25519PublicKey.from_public_bytes(raw))
        except (ValueError,TypeError) as exc: raise OfflineError('Invalid independent review key.', 'unsafe_trust') from exc
    _keys(approvals, {'schema_version','statements'})
    if approvals['schema_version'] != 1 or not isinstance(approvals['statements'], list) or len(approvals['statements']) > 30:
        fail('Invalid independent review statements.', 'clinical_review_required')
    required_modes = {lesson['mode'] for lesson in pack['lessons']}
    accepted = {}
    for envelope in approvals['statements']:
        _keys(envelope, {'signed','key_id','signature'})
        key_id = envelope['key_id']
        if key_id not in keys or key_id in policy['revoked_key_ids']: continue
        key, public = keys[key_id]; signed = envelope['signed']
        try:
            public.verify(base64.b64decode(envelope['signature'], validate=True), canonical(signed))
        except (InvalidSignature,ValueError,TypeError): continue
        _keys(signed, {'schema_version','domain','component_id','version','pack_sha256','languages','modes','role','reviewer_id','issued_at','expires_at','license'})
        if signed['schema_version'] != 1 or signed['domain'] != 'offlinewerk.clinical-approval.v1': continue
        if any(signed[name] != expected for name,expected in {'component_id':pack['id'],'version':pack['version'],'pack_sha256':digest,'role':key['role'],'reviewer_id':key['reviewer_id'],'license':pack['license']['spdx']}.items()): continue
        if pack['id'] not in key['components'] and '*' not in key['components']: continue
        if not isinstance(signed['languages'], list) or set(signed['languages']) != LANGUAGES or not LANGUAGES <= set(key['languages']): continue
        if not isinstance(signed['modes'], list) or not required_modes <= set(signed['modes']) <= {'learning','emergency'}: continue
        issued, expires = signed['issued_at'], signed['expires_at']
        if type(issued) is not int or type(expires) is not int or not issued < expires or expires - issued > 366*86400: continue
        if issued > current + 300: fail('The clock is earlier than the clinical review.', 'clock_invalid')
        if current >= expires: continue
        accepted[key['role']] = {'role':key['role'],'reviewer_id':key['reviewer_id'],'key_id':key_id,'expires_at':expires}
    if set(accepted) != REVIEW_ROLES or len({entry['reviewer_id'] for entry in accepted.values()}) != 3:
        fail('Exact-version clinical, editorial and translation approvals from independent reviewers are required.', 'clinical_review_required')
    if current >= _date(pack['review']['review_due']): fail('This clinical edition needs renewed independent review.', 'clinical_review_expired')
    return {'status':'independently-approved','roles':list(accepted.values()),'expires_at':min(entry['expires_at'] for entry in accepted.values())}


def verify_clinical_approvals(pack, digest, approvals, trust_path=TRUST_PATH, *, trust_owner=0, now=None):
    try:
        return _verify_clinical_approvals(pack,digest,approvals,trust_path,trust_owner=trust_owner,now=now)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:
        raise OfflineError('Malformed independent clinical review evidence.', 'clinical_review_required') from exc


def validate_instruction_payload(item, payload, *, review_trust=TRUST_PATH, trust_owner=0, now=None, validate=lambda: None):
    """Component-updater hook: reject unapproved clinical bytes before activation."""
    if item.get('app_id')!='first-aid' and not item.get('id','').startswith('guide-'):
        return None
    raw = _read_file(Path(payload).absolute(),8*1024**2,validate)
    contents = {}; total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if not 1<=len(archive.infolist())<=MAX_FILES: fail('Too many files in an instruction payload.')
            for entry in archive.infolist():
                if entry.filename.startswith('/') or '\\' in entry.filename or any(part in ('','..','.') for part in entry.filename.rstrip('/').split('/')):
                    fail('Unsafe instruction archive path.','unsafe_archive')
                kind = (entry.external_attr>>16)&0o170000
                if entry.flag_bits&1 or kind not in (0,stat.S_IFREG,stat.S_IFDIR) or entry.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED,zipfile.ZIP_BZIP2):
                    fail('Unsupported instruction archive member.','unsafe_archive')
                if entry.is_dir(): continue
                total += entry.file_size
                if entry.filename in contents or entry.file_size>MAX_PACK or total>8*1024**2:
                    fail('Instruction payload exceeds its bounds.')
                validate()
                contents[entry.filename]=archive.read(entry)
    except (zipfile.BadZipFile,OSError,EOFError,RuntimeError,zlib.error) as exc:
        raise OfflineError('Invalid instruction archive.','artifact_integrity') from exc
    if 'pack.json' not in contents: fail('Instruction payload lacks pack.json.')
    pack = validate_pack(_decode(contents['pack.json']))
    if any(pack[key]!=item.get(key) for key in ('id','app_id','version')): fail('Instruction payload identity differs from its component.','artifact_integrity')
    digest = hashlib.sha256(contents['pack.json']).hexdigest()
    _check_pinned_digest(pack['id'], pack['version'], digest)
    if pack['safety_class']=='clinical':
        if 'approvals.json' not in contents: fail('Independent clinical approval evidence is missing.','clinical_review_required')
        return verify_clinical_approvals(pack,digest,_decode(contents['approvals.json']),review_trust,trust_owner=trust_owner,now=now)
    return {'status':'nonclinical-original' if pack['provenance']['kind']=='original' else 'nonclinical-adaptation'}


def emergency_information(language='en'):
    if language not in LANGUAGES: fail('Unsupported language.', 'invalid_language')
    return {'clinical_pack_included':False,'jurisdiction':'EU','number':'112',
            'title': {'en':'Emergency help','de':'Hilfe im Notfall'}[language],
            'text': {'en':'For an immediate emergency in the European Union, call 112 on a working telephone and follow the emergency operator. Outside the EU, use the local emergency number. OfflineWerk cannot place or guarantee a call when telephone networks are unavailable.',
                     'de':'Rufe bei einem akuten Notfall in der Europäischen Union mit einem funktionierenden Telefon die 112 und folge der Leitstelle. Außerhalb der EU gilt die örtliche Notrufnummer. OfflineWerk kann bei ausgefallenen Telefonnetzen keinen Anruf herstellen oder garantieren.'}[language],
            'source':'https://digital-strategy.ec.europa.eu/en/policies/112','checked_at':'2026-12-01'}


class InstructionLibrary:
    def __init__(self, storage, *, updater=None, bundled_root=BUNDLED_ROOT, review_trust=TRUST_PATH, trust_owner=0, now=None):
        self.storage = storage
        self.updater = updater or ComponentUpdater(storage)
        self.bundled_root = Path(bundled_root).absolute()
        if self.bundled_root == BUNDLED_ROOT and not self.bundled_root.is_dir():
            # Source checkouts can use the same fixed files; digest pins still apply.
            self.bundled_root = Path(__file__).resolve().parents[2] / 'catalogs/instructions'
        self.review_trust = review_trust
        self.trust_owner = trust_owner
        self.now = now

    def _time(self): return int(time.time() if self.now is None else self.now)

    def _pack(self, component_id):
        self.storage.validate()
        record = self.updater.active_content(component_id)
        if record.get('app_id') not in APPS or not component_id.startswith('guide-'):
            fail('Not an instructional component.', 'not_found')
        expected = f"apps/{record['app_id']}/packs/{component_id}/{record['version']}"
        if record.get('path') != expected or not isinstance(record.get('files'), list) or not 1 <= len(record['files']) <= MAX_FILES:
            fail('Instruction generation receipt is invalid.', 'artifact_integrity')
        contents = {}
        for item in record['files']:
            if not isinstance(item, dict) or set(item) != {'path','sha256','bytes'} or not isinstance(item['path'],str) or item['path'] in contents:
                fail('Instruction file receipt is invalid.', 'artifact_integrity')
            path = self.storage.safe_path(expected + '/' + item['path'])
            if type(item['bytes']) is not int or not 0 <= item['bytes'] <= MAX_PACK: fail('Instruction asset is too large.', 'artifact_integrity')
            raw = _read_file(path, MAX_PACK, self.storage.validate)
            if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
                fail('Instruction bytes differ from the installed generation.', 'artifact_integrity')
            contents[item['path']] = raw
        if 'pack.json' not in contents: fail('The instruction manifest is missing.', 'artifact_integrity')
        raw = contents['pack.json']; pack = validate_pack(_decode(raw)); digest = hashlib.sha256(raw).hexdigest()
        if any(pack[key] != record[key] for key in ('id','app_id','version')): fail('Instruction and component identities differ.', 'artifact_integrity')
        _check_pinned_digest(component_id, pack['version'], digest)
        if pack['safety_class'] == 'clinical':
            if 'approvals.json' not in contents: fail('Independent clinical approval evidence is missing.', 'clinical_review_required')
            review = verify_clinical_approvals(pack, digest, _decode(contents['approvals.json']), self.review_trust, trust_owner=self.trust_owner, now=self._time())
        else:
            review = {'status':'review-due' if self._time() >= _date(pack['review']['review_due']) else 'original-practice-guide',
                      'independent_specialist_review':False,'review_due':pack['review']['review_due']}
        self.storage.validate()
        current = self.updater.active_content(component_id)
        if any(current.get(key)!=record.get(key) for key in ('id','version','artifact_sha256','path')):
            fail('The active instruction edition changed; reopen the lesson.', 'component_changed')
        return pack, digest, review

    def install_bundled(self):
        """Install only exact original nonclinical data shipped with this package."""
        if not AppPlatform(self.storage).status()['ready']: fail('Prepare application data first.', 'migration_required')
        prepared = []
        for component_id, spec in BUNDLED.items():
            path = self.bundled_root / spec['file']
            raw = _read_file(path, MAX_PACK)
            if hashlib.sha256(raw).hexdigest() != spec['sha256']: fail('Bundled instruction data differs from this application version.', 'artifact_integrity')
            pack = validate_pack(_decode(raw))
            if pack['id'] != component_id or pack['app_id'] != spec['app_id'] or pack['version'] != spec['version'] or pack['safety_class'] != 'nonclinical' or pack['provenance']['kind'] != 'original':
                fail('Only pinned original nonclinical packs can bootstrap.', 'invalid_instruction_pack')
            prepared.append((pack, raw))
        installed = []; retained = []; transaction = 'guides-' + uuid.uuid4().hex
        with self.storage.lock():
            state = self.updater._local_state()
            pending = self.storage.safe_path('system/updates/transaction.json')
            if pending.exists() and decode(_read_file(pending, MAX_PACK)).get('stage') not in {'completed','cancelled'}:
                fail('Recover the pending component update first.', 'update_pending')
            for pack, raw in prepared:
                if pack['id'] in state['installed']:
                    active, _, _ = self._pack(pack['id'])
                    if active['version'] not in PREVIOUS_PINS.get(pack['id'], {}):
                        retained.append(pack['id'])
                        continue
                if any(entry['id'] == pack['id'] and entry['version'] == pack['version'] for entry in state['revoked']):
                    fail('This bundled instruction edition was withdrawn.', 'component_revoked')
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as target:
                    target.writestr(zipfile.ZipInfo('pack.json', (2026,1,1,0,0,0)), raw)
                payload = archive.getvalue(); digest = hashlib.sha256(payload).hexdigest()
                stage = self.storage.safe_path(f'staging/instructions/{pack["id"]}-{digest}.zip')
                self.storage.ensure_space(len(payload) * 3); stage.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                if stage.exists():
                    if _read_file(stage, MAX_PACK+1024, self.storage.validate) != payload: fail('Instruction staging conflict.', 'artifact_integrity')
                else:
                    with stage.open('xb') as handle:
                        handle.write(payload); handle.flush(); os.fsync(handle.fileno())
                    fsync_directory(stage.parent)
                item = {'id':pack['id'],'app_id':pack['app_id'],'version':pack['version'],
                        'artifact':{'sha256':digest},'source':{'kind':'bundled-original','license':pack['license']['spdx'],'url':'https://github.com/'+REPOSITORY,'revision':pack['version']}}
                record = self.updater._activate_content(item, stage, transaction)
                state['installed'][pack['id']] = record
                self.storage.atomic_json(self.storage.safe_path('system/updates/components.json'), state)
                stage.unlink(); installed.append(pack['id'])
        return {'ok':True,'installed':installed,'retained':retained,'clinical_pack_included':False}

    def catalog(self, app_id, language='en', query=''):
        if app_id not in APPS or language not in LANGUAGES: fail('Unknown instruction app or language.', 'invalid_request')
        if not isinstance(query, str) or len(query)>256: fail('Search text is too long.', 'invalid_query')
        needle = unicodedata.normalize('NFKC', query).casefold().strip()
        packs = []; unavailable = []
        installed = self.updater.status()['installed']
        for record in installed:
            if record.get('app_id') != app_id or not record.get('id','').startswith('guide-'): continue
            try: pack,digest,review = self._pack(record['id'])
            except (OfflineError,OSError) as exc:
                unavailable.append({'id':record['id'],'version':record['version'],'reason':getattr(exc,'code','content_unavailable')}); continue
            lessons = []
            for lesson in pack['lessons']:
                searchable = ' '.join([lesson['title'][language],lesson['summary'][language],*lesson['tags'][language],*[step['text'][language] for step in lesson['steps']]])
                if needle and needle not in unicodedata.normalize('NFKC',searchable).casefold(): continue
                lessons.append({'id':lesson['id'],'title':lesson['title'][language],'summary':lesson['summary'][language],'mode':lesson['mode'],'steps':len(lesson['steps']),'scene_id':lesson.get('scene_id')})
            packs.append({'id':pack['id'],'version':pack['version'],'title':pack['title'][language],'summary':pack['summary'][language],'pack_sha256':digest,'review':review,'license':pack['license'],'lessons':lessons})
        return {'app_id':app_id,'packs':packs,'unavailable':unavailable,'bundled_available':app_id!='first-aid',
                'clinical_pack_included':False,'query':query}

    def lesson(self, component_id, lesson_id, language='en', mode='learning'):
        if language not in LANGUAGES or mode not in {'learning','emergency'}: fail('Unknown language or view mode.', 'invalid_request')
        pack,digest,review = self._pack(component_id)
        lesson = next((item for item in pack['lessons'] if item['id']==lesson_id),None)
        if lesson is None or lesson['mode']!=mode: fail('This lesson is unavailable in the selected mode.', 'not_found')
        def translate(value):
            if isinstance(value,dict):
                if set(value)==LANGUAGES: return value[language]
                return {key:translate(item) for key,item in value.items()}
            if isinstance(value,list): return [translate(item) for item in value]
            return value
        result = translate(lesson)
        result.update(component_id=pack['id'],app_id=pack['app_id'],version=pack['version'],pack_sha256=digest,review=review,
                      license=pack['license'],provenance=translate(pack['provenance']),review_note=pack['review']['note'][language],
                      source_details=[translate(source) for source in pack['references'] if source['id'] in lesson['references']])
        art = ILLUSTRATIONS.get(lesson.get('illustration_id'), {})
        if 'plate' in art:
            result['plate'] = translate(art['plate'])
        if 'credit' in art:
            result['illustration_credit'] = art['credit']
        if 'clinical_context' in pack: result['clinical_context']=translate(pack['clinical_context'])
        result['progress'] = self.progress(component_id,lesson_id,pack=pack,digest=digest)
        return result

    @staticmethod
    def _progress_id(component_id, version, digest, lesson_id):
        return 'guide-' + hashlib.sha256(canonical([component_id,version,digest,lesson_id])).hexdigest()[:40]

    def progress(self, component_id, lesson_id, *, pack=None, digest=None):
        if pack is None: pack,digest,_ = self._pack(component_id)
        if lesson_id not in {lesson['id'] for lesson in pack['lessons']}: fail('Unknown lesson.', 'not_found')
        record_id = self._progress_id(component_id,pack['version'],digest,lesson_id)
        try: return AppState(self.storage,pack['app_id']).get_record('guide-progress',record_id)
        except OfflineError as exc:
            if exc.code!='not_found': raise
            return {'id':record_id,'revision':0,'data':{'completed_steps':[],'checked_items':[],'answers':{},'note':''},'updated_at':None}

    def save_progress(self, component_id, lesson_id, data, expected_revision, *, language='en'):
        if language not in LANGUAGES or type(expected_revision) is not int or expected_revision<0: fail('Invalid progress revision or language.', 'invalid_request')
        pack,digest,_ = self._pack(component_id)
        lesson = next((item for item in pack['lessons'] if item['id']==lesson_id),None)
        if lesson is None: fail('Unknown lesson.', 'not_found')
        _keys(data, {'completed_steps','checked_items','answers','note'})
        for field,allowed in (('completed_steps',{x['id'] for x in lesson['steps']}),('checked_items',{x['id'] for x in lesson['checklist']})):
            if not isinstance(data[field],list) or len(data[field])>50 or any(not isinstance(value,str) for value in data[field]) or not set(data[field])<=allowed: fail('Unknown progress checkbox.', 'invalid_request')
        if not isinstance(data['answers'],dict) or not set(data['answers'])<={x['id'] for x in lesson['questions']}: fail('Unknown knowledge check.', 'invalid_request')
        score = 0
        for question in lesson['questions']:
            answer = data['answers'].get(question['id'])
            if answer is not None and answer not in {item['id'] for item in question['options']}: fail('Unknown answer option.', 'invalid_request')
            if answer==question['answer']: score += 1
        if not isinstance(data['note'],str) or len(data['note'])>12000 or '\0' in data['note']: fail('The personal note exceeds its bound.', 'invalid_request')
        payload = {'component_id':component_id,'version':pack['version'],'pack_sha256':digest,'lesson_id':lesson_id,
                   'title':lesson['title'][language], 'completed_steps':sorted(set(data['completed_steps'])),
                   'checked_items':sorted(set(data['checked_items'])),'answers':data['answers'],'note':data['note'],
                   'correct_answers':score,'question_count':len(lesson['questions']),
                   'practice_complete':len(set(data['completed_steps']))==len(lesson['steps']) and len(set(data['checked_items']))==len(lesson['checklist']) and score==len(lesson['questions'])}
        self.storage.validate()
        return AppState(self.storage,pack['app_id']).put_record('guide-progress',self._progress_id(component_id,pack['version'],digest,lesson_id),payload,expected_revision=expected_revision)

    def history(self, app_id):
        if app_id not in APPS: fail('Unknown instruction app.', 'invalid_request')
        return {'app_id':app_id,'records':AppState(self.storage,app_id).list_records('guide-progress',limit=100)}
