"""Real content generations, SQLite progress and independent Ed25519 approvals."""
import base64
import copy
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import zipfile

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from offlinewerk.components import ComponentUpdater,canonical,REPOSITORY
from offlinewerk.errors import OfflineError
from offlinewerk.instructions import InstructionLibrary,BUNDLED,validate_pack,verify_clinical_approvals,validate_instruction_payload,emergency_information
from offlinewerk import instruction_http
from offlinewerk.platform import AppPlatform,AppState
from test_storage import VolumeFixture

ROOT=Path(__file__).resolve().parents[1]


def public_key(private):
    raw=private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    return hashlib.sha256(raw).hexdigest(),base64.b64encode(raw).decode()


class InstructionTests(VolumeFixture):
    def setUp(self):
        super().setUp()
        space=mock.patch('offlinewerk.storage.shutil.disk_usage',return_value=SimpleNamespace(total=200*1024**3,free=100*1024**3,used=100*1024**3))
        space.start();self.addCleanup(space.stop)
        AppPlatform(self.storage).migrate()
        self.now=int(datetime(2026,12,1,tzinfo=timezone.utc).timestamp())
        self.publisher=Ed25519PrivateKey.generate()
        publisher_id,publisher_public=public_key(self.publisher)
        self.publisher_id=publisher_id
        self.trust=self.base/'component-trust.json'
        self.trust.write_bytes(canonical({'schema_version':1,'repository':REPOSITORY,'keys':[{'id':publisher_id,'public_key':publisher_public,'roles':['content'],'components':['*']}],'revoked_key_ids':[]}))
        self.trust.chmod(0o600)
        self.review_trust=self.base/'review-trust.json'
        self.review_trust.write_bytes(canonical({'schema_version':1,'repository':REPOSITORY,'keys':[],'revoked_key_ids':[]}));self.review_trust.chmod(0o600)
        self.updater=ComponentUpdater(self.storage,self.trust,self.base/'host.json',now=self.now,trust_owner=os.getuid(),arch='amd64',instruction_trust=self.review_trust)
        self.library=InstructionLibrary(self.storage,updater=self.updater,bundled_root=ROOT/'catalogs/instructions',review_trust=self.review_trust,trust_owner=os.getuid(),now=self.now)
        self.sequence=0

    def pack(self,app='preparedness'):
        return json.loads((ROOT/'catalogs/instructions'/f'{app}-basics.json').read_text())

    def clinical(self):
        pack=self.pack();pack.update(id='guide-first-aid-fixture',app_id='first-aid',safety_class='clinical')
        pack['title']={'en':'TEST FIXTURE — no treatment instruction','de':'TESTDATEN — keine Behandlungsanweisung'}
        pack['review']['status']='awaiting-independent-approval'
        pack['clinical_context']={key:{'en':'TEST FIXTURE ONLY','de':'NUR TESTDATEN'} for key in ('audience','jurisdiction','population','source_edition')}
        pack['lessons']=pack['lessons'][:1];pack['lessons'][0]['mode']='emergency'
        return pack

    def approvals(self,pack):
        digest=hashlib.sha256(canonical(pack)).hexdigest();keys=[];statements=[];private={}
        for role in ('clinical','editorial','translation'):
            key=Ed25519PrivateKey.generate();private[role]=key;key_id,raw=public_key(key)
            keys.append({'id':key_id,'public_key':raw,'role':role,'reviewer_id':'fixture-'+role,'components':[pack['id']],'languages':['en','de']})
            statement={'schema_version':1,'domain':'offlinewerk.clinical-approval.v1','component_id':pack['id'],'version':pack['version'],'pack_sha256':digest,'languages':['en','de'],'modes':['learning','emergency'],'role':role,'reviewer_id':'fixture-'+role,'issued_at':self.now-30,'expires_at':self.now+3600,'license':pack['license']['spdx']}
            statements.append({'signed':statement,'key_id':key_id,'signature':base64.b64encode(key.sign(canonical(statement))).decode()})
        self.review_trust.write_bytes(canonical({'schema_version':1,'repository':REPOSITORY,'keys':keys,'revoked_key_ids':[]}))
        return {'schema_version':1,'statements':statements},private

    def resign(self,approval,private):
        approval['signature']=base64.b64encode(private[approval['signed']['role']].sign(canonical(approval['signed']))).decode()

    def bundle(self,pack,approvals=None):
        self.sequence+=1;folder=self.base/f'bundle-{self.sequence}';folder.mkdir()
        payload=folder/'pack.zip'
        with zipfile.ZipFile(payload,'w') as archive:
            archive.writestr('pack.json',canonical(pack))
            if approvals is not None:archive.writestr('approvals.json',canonical(approvals))
        item={'id':pack['id'],'app_id':pack['app_id'],'type':'content','content_schema':1,'version':pack['version'],'architectures':['all'],'base':'debian-13','core_api':[1,1],'data_layout':[2,2],'state_schema':{'read':[1,1],'write':[1,1],'after':1},'dependencies':[],
              'source':{'license':pack['license']['spdx'],'url':'https://github.com/'+REPOSITORY,'revision':pack['version']},'artifact':{'file':'pack.zip','sha256':hashlib.sha256(payload.read_bytes()).hexdigest(),'bytes':payload.stat().st_size}}
        signed={'schema_version':1,'repository':REPOSITORY,'channel':'content-stable','sequence':self.sequence,'issued_at':self.now-10,'expires_at':self.now+3600,'components':[item],'revoked':[]}
        (folder/'catalog.json').write_bytes(canonical({'signed':signed,'signatures':[{'key_id':self.publisher_id,'signature':base64.b64encode(self.publisher.sign(canonical(signed))).decode()}]}))
        return folder,item

    def activate(self,pack,approvals=None):
        folder,item=self.bundle(pack,approvals)
        validate_instruction_payload(item,folder/'pack.zip',review_trust=self.review_trust,trust_owner=os.getuid(),now=self.now,validate=self.storage.validate)
        self.updater.apply_bundle(folder)
        return folder,item

    def progress_data(self,lesson):
        return {'completed_steps':[item['id'] for item in lesson['steps']],'checked_items':[item['id'] for item in lesson['checklist']],
                'answers':{item['id']:item['answer'] for item in lesson['questions']},'note':'My own practice note'}

    def test_explicit_install_has_thirteen_real_bilingual_lessons_and_fixed_hashes(self):
        self.assertEqual(self.library.catalog('preparedness')['packs'],[])
        self.assertEqual(list(self.storage.safe_path('apps/preparedness/packs').iterdir()),[])
        result=self.library.install_bundled();self.assertEqual(len(result['installed']),4)
        counts=[]
        for app in ('preparedness','outdoors','repair'):
            en=self.library.catalog(app,'en');de=self.library.catalog(app,'de')
            self.assertEqual(en['packs'][0]['id'],de['packs'][0]['id'])
            counts.append(len(en['packs'][0]['lessons']))
            for entry in en['packs'][0]['lessons']:
                lesson=self.library.lesson(en['packs'][0]['id'],entry['id'])
                self.assertGreaterEqual(len(lesson['steps']),4)
                self.assertGreater(sum(len(step['text']) for step in lesson['steps']),500)
                self.assertEqual(lesson['review']['status'],'original-practice-guide')
        self.assertEqual(sum(counts),13)
        self.assertFalse(result['clinical_pack_included'])
        self.assertEqual(self.library.catalog('first-aid')['packs'],[])

    def test_bootstrap_tampering_is_refused_before_any_pack_write(self):
        replacement=self.base/'bundled';replacement.mkdir()
        for spec in BUNDLED.values():
            (replacement/spec['file']).write_bytes((ROOT/'catalogs/instructions'/spec['file']).read_bytes()+b' ')
        self.library.bundled_root=replacement
        self.assert_code('artifact_integrity',self.library.install_bundled)
        self.assertFalse(self.storage.safe_path('system/updates/components.json').exists())

    def test_progress_real_sqlite_revisions_score_and_repeat_install(self):
        self.library.install_bundled()
        component='guide-preparedness-basics';lesson_id='household-outage-plan';lesson=self.library.lesson(component,lesson_id)
        saved=self.library.save_progress(component,lesson_id,self.progress_data(lesson),0)
        self.assertTrue(saved['data']['practice_complete'])
        self.assert_code('revision_conflict',self.library.save_progress,component,lesson_id,self.progress_data(lesson),0)
        self.assertEqual(len(self.library.install_bundled()['retained']),4)
        self.assertEqual(self.library.lesson(component,lesson_id)['progress']['data']['note'],'My own practice note')
        self.assertEqual(AppState(self.storage,'preparedness').search('My own practice')[0]['kind'],'guide-progress')

    def test_invalid_progress_does_not_change_records(self):
        self.library.install_bundled();component='guide-outdoors-basics';id='overhand-knot-practice';lesson=self.library.lesson(component,id)
        for field,value in [('completed_steps',['invented-step']),('checked_items',['invented-check']),('answers',{'scope':'unknown'}),('note','x'*12001)]:
            data=self.progress_data(lesson);data[field]=value
            self.assert_code('invalid_request',self.library.save_progress,component,id,data,0)
        self.assertEqual(self.library.progress(component,id)['revision'],0)

    def test_new_version_does_not_overwrite_old_personal_notes_or_bootstrap_downgrade(self):
        self.library.install_bundled();component='guide-preparedness-basics';id='household-outage-plan'
        lesson=self.library.lesson(component,id);self.library.save_progress(component,id,self.progress_data(lesson),0)
        pack=self.pack();pack['version']='1.2.0';pack['lessons'][0]['steps'][0]['text']['en']+=' Added test-edition text.'
        self.activate(pack)
        current=self.library.lesson(component,id)
        self.assertEqual(current['version'],'1.2.0');self.assertEqual(current['progress']['revision'],0)
        self.library.save_progress(component,id,{**self.progress_data(current),'note':'Current note'},0)
        notes={row['data']['note'] for row in self.library.history('preparedness')['records']}
        self.assertEqual(notes,{'Current note','My own practice note'})
        self.library.install_bundled();self.assertEqual(self.library.lesson(component,id)['version'],'1.2.0')

    def test_signed_withdrawal_blocks_reads_and_reinstallation(self):
        self.library.install_bundled();component='guide-outdoors-basics'
        folder=self.base/'withdrawal';folder.mkdir()
        signed={'schema_version':1,'repository':REPOSITORY,'channel':'content-stable','sequence':1,'issued_at':self.now-10,'expires_at':self.now+3600,'components':[],'revoked':[{'id':component,'version':BUNDLED[component]['version'],'type':'content'}]}
        (folder/'catalog.json').write_bytes(canonical({'signed':signed,'signatures':[{'key_id':self.publisher_id,'signature':base64.b64encode(self.publisher.sign(canonical(signed))).decode()}]}))
        self.updater.apply_bundle(folder)
        self.assert_code('component_revoked',self.library.lesson,component,'overhand-knot-practice')
        self.assertEqual(self.library.catalog('outdoors')['unavailable'][0]['reason'],'component_revoked')
        self.assert_code('component_revoked',self.library.install_bundled)

    def test_modified_bytes_and_rewritten_builtin_receipt_cannot_override_pin(self):
        self.library.install_bundled();component='guide-repair-basics'
        record=self.updater.active_content(component);file=self.storage.safe_path(record['path']+'/pack.json')
        raw=file.read_bytes()+b' ';file.chmod(0o600);file.write_bytes(raw)
        self.assert_code('artifact_integrity',self.library.lesson,component,'equipment-triage')
        state=self.updater._local_state();entry=state['installed'][component]['files'][0]
        entry.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        self.storage.atomic_json(self.storage.safe_path('system/updates/components.json'),state)
        self.assert_code('artifact_integrity',self.library.lesson,component,'equipment-triage')

    def test_bootstrap_interruption_retries_immutable_generation_without_note_loss(self):
        actual=self.updater._activate_content;raised=False
        def interrupt(*args):
            nonlocal raised
            result=actual(*args)
            if not raised:raised=True;raise OSError('simulated outage after generation pointer')
            return result
        with mock.patch.object(self.updater,'_activate_content',side_effect=interrupt):
            with self.assertRaises(OSError):self.library.install_bundled()
        AppState(self.storage,'preparedness').put_record('note','after-outage',{'title':'New personal edit','text':'Keep me'},expected_revision=0)
        self.library.install_bundled()
        self.assertEqual(AppState(self.storage,'preparedness').get_record('note','after-outage')['data']['text'],'Keep me')
        self.assertEqual(len(self.library.catalog('preparedness')['packs']),1)

    def test_missing_drive_and_symlink_content_fail_closed(self):
        self.library.install_bundled();self.missing=True
        self.assert_code('volume_missing',self.library.catalog,'preparedness')
        self.missing=False;record=self.updater.active_content('guide-preparedness-basics')
        file=self.storage.safe_path(record['path']+'/pack.json');raw=file.read_bytes();file.unlink()
        other=self.base/'outside.json';other.write_bytes(raw);file.symlink_to(other)
        self.assert_code('unsafe_path',self.library.lesson,'guide-preparedness-basics','household-outage-plan')

    def test_clinical_activation_hook_rejects_self_assertion_and_empty_trust(self):
        pack=self.clinical();folder,item=self.bundle(pack)
        self.assert_code('clinical_review_required',validate_instruction_payload,item,folder/'pack.zip',review_trust=self.review_trust,trust_owner=os.getuid(),now=self.now)
        self.assertEqual(list(self.storage.safe_path('apps/first-aid/packs').iterdir()),[])
        approvals,_=self.approvals(pack)
        self.review_trust.write_bytes(canonical({'schema_version':1,'repository':REPOSITORY,'keys':[],'revoked_key_ids':[]}))
        folder,item=self.bundle(pack,approvals)
        self.assert_code('clinical_review_required',validate_instruction_payload,item,folder/'pack.zip',review_trust=self.review_trust,trust_owner=os.getuid(),now=self.now)
        pack['review']['status']='approved'
        self.assert_code('invalid_instruction_pack',validate_pack,pack)

    def test_three_real_independent_signatures_allow_exact_fixture_and_mode(self):
        pack=self.clinical();approvals,_=self.approvals(pack);self.activate(pack,approvals)
        lesson=self.library.lesson(pack['id'],pack['lessons'][0]['id'],mode='emergency')
        self.assertEqual(lesson['review']['status'],'independently-approved')
        self.assertEqual(len({entry['reviewer_id'] for entry in lesson['review']['roles']}),3)
        self.assert_code('not_found',self.library.lesson,pack['id'],pack['lessons'][0]['id'],mode='learning')
        pack['lessons'][0]['steps'][0]['text']['en']+=' Changed after review.'
        digest=hashlib.sha256(canonical(pack)).hexdigest()
        self.assert_code('clinical_review_required',verify_clinical_approvals,pack,digest,approvals,self.review_trust,trust_owner=os.getuid(),now=self.now)

    def test_wrong_role_missing_translation_language_and_scope_are_rejected(self):
        pack=self.clinical();approvals,private=self.approvals(pack);digest=hashlib.sha256(canonical(pack)).hexdigest()
        for change in ('missing','language','mode','version','license'):
            altered=copy.deepcopy(approvals)
            if change=='missing':altered['statements'].pop()
            else:
                statement=altered['statements'][-1]
                statement['signed'][{'language':'languages','mode':'modes','version':'version','license':'license'}[change]]={'language':['en'],'mode':['learning'],'version':'9.9.9','license':'CC-BY-4.0'}[change]
                self.resign(statement,private)
            self.assert_code('clinical_review_required',verify_clinical_approvals,pack,digest,altered,self.review_trust,trust_owner=os.getuid(),now=self.now)

    def test_shared_reviewer_identity_cannot_satisfy_independence(self):
        pack=self.clinical();approvals,private=self.approvals(pack);policy=json.loads(self.review_trust.read_text())
        for key in policy['keys']:key['reviewer_id']='same-person'
        for entry in approvals['statements']:entry['signed']['reviewer_id']='same-person';self.resign(entry,private)
        self.review_trust.write_bytes(canonical(policy))
        self.assert_code('clinical_review_required',verify_clinical_approvals,pack,hashlib.sha256(canonical(pack)).hexdigest(),approvals,self.review_trust,trust_owner=os.getuid(),now=self.now)

    def test_review_key_revocation_expiry_and_unsafe_policy_block_existing_pack(self):
        pack=self.clinical();approvals,_=self.approvals(pack);self.activate(pack,approvals)
        policy=json.loads(self.review_trust.read_text());policy['revoked_key_ids']=[policy['keys'][0]['id']];self.review_trust.write_bytes(canonical(policy))
        self.assert_code('clinical_review_required',self.library.lesson,pack['id'],pack['lessons'][0]['id'],mode='emergency')
        policy['revoked_key_ids']=[];self.review_trust.write_bytes(canonical(policy));self.library.now=self.now+4000
        self.assert_code('clinical_review_required',self.library.lesson,pack['id'],pack['lessons'][0]['id'],mode='emergency')
        self.library.now=self.now;self.review_trust.chmod(0o666)
        self.assert_code('unsafe_trust',self.library.lesson,pack['id'],pack['lessons'][0]['id'],mode='emergency')

    def test_restricted_license_arbitrary_scene_and_malformed_schema_are_refused(self):
        for field,value in [('license',{**self.pack()['license'],'spdx':'CC-BY-NC-SA-4.0'}),('app_id',[]),('title',{'en':'English only'})]:
            pack=self.pack();pack[field]=value
            self.assert_code('license_restricted' if field=='license' else 'invalid_instruction_pack',validate_pack,pack)
        pack=self.pack('outdoors');pack['lessons'][0]['scene_id']='https://example.test/execute.js'
        self.assert_code('invalid_instruction_pack',validate_pack,pack)
        pack=self.pack();pack['lessons'][0]['script']='alert(1)'
        self.assert_code('invalid_instruction_pack',validate_pack,pack)

    def test_search_is_bilingual_local_and_emergency_information_needs_no_drive(self):
        self.library.install_bundled()
        result=self.library.catalog('outdoors','de','Lagerfeuer')
        self.assertEqual([x['id'] for x in result['packs'][0]['lessons']],['permitted-small-campfire'])
        self.missing=True
        self.assertEqual(emergency_information('de')['number'],'112')
        replies=[];handler=SimpleNamespace(server=SimpleNamespace(manager=SimpleNamespace(storage=lambda:(_ for _ in ()).throw(OfflineError('No drive','volume_missing')))),_json=lambda code,value:replies.append((code,value)))
        self.assertTrue(instruction_http.get(handler,'/api/instructions/emergency',{'lang':['en']}))
        self.assertEqual(replies[-1][0],200)
        self.assertFalse(replies[-1][1]['clinical_pack_included'])

    def test_http_install_read_and_progress_use_real_library(self):
        replies=[];manager=SimpleNamespace(storage=lambda:self.storage,start_action=lambda kind,callback:callback())
        handler=SimpleNamespace(server=SimpleNamespace(manager=manager),_json=lambda code,value:replies.append((code,value)))
        self.assertTrue(instruction_http.post(handler,'/api/instructions/install-bundled',{}))
        self.assertEqual(len(replies[-1][1]['installed']),4)
        component='guide-preparedness-basics';id='household-outage-plan'
        self.assertTrue(instruction_http.get(handler,'/api/instructions/lesson',{'component':[component],'lesson':[id]}))
        lesson=replies[-1][1]
        instruction_http.post(handler,'/api/instructions/progress',{'component':component,'lesson':id,'expected_revision':0,'data':self.progress_data(lesson)})
        self.assertTrue(replies[-1][1]['data']['practice_complete'])
        self.assert_code('invalid_request',instruction_http.post,handler,'/api/instructions/install-bundled',{'path':'/untrusted'})

    def test_reviewer_utility_uses_encrypted_keys_and_confirmed_exact_bytes(self):
        spec=importlib.util.spec_from_file_location('instruction_review_tool',ROOT/'scripts/instruction-review.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        pack=self.clinical();_approvals,private=self.approvals(pack)
        file=self.base/'reviewed-pack.json';file.write_bytes(canonical(pack));digest=hashlib.sha256(file.read_bytes()).hexdigest()
        statements=[]
        for role,key in private.items():
            path=self.base/(role+'.pem')
            path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(b'fixture-key-passphrase')));path.chmod(0o600)
            statements.append(module.sign_approval(file,path,'fixture-'+role,role,self.now+3600,digest,b'fixture-key-passphrase',now=self.now))
        result=verify_clinical_approvals(pack,digest,{'schema_version':1,'statements':statements},self.review_trust,trust_owner=os.getuid(),now=self.now)
        self.assertEqual(result['status'],'independently-approved')
        self.assert_code('review_changed',module.sign_approval,file,path,'fixture-translation','translation',self.now+3600,'0'*64,b'fixture-key-passphrase',now=self.now)
        self.assert_code('authorization_required',module.sign_approval,file,path,'fixture-translation','translation',self.now+3600,digest,b'wrong-password',now=self.now)

    def test_future_review_clock_and_pack_review_deadline_fail_closed(self):
        pack=self.clinical();pack['review']['review_due']='2026-12-02';approvals,private=self.approvals(pack);digest=hashlib.sha256(canonical(pack)).hexdigest()
        self.assert_code('clock_invalid',verify_clinical_approvals,pack,digest,approvals,self.review_trust,trust_owner=os.getuid(),now=self.now-3600)
        for entry in approvals['statements']:
            entry['signed']['expires_at']=self.now+3*86400;self.resign(entry,private)
        self.assert_code('clinical_review_expired',verify_clinical_approvals,pack,digest,approvals,self.review_trust,trust_owner=os.getuid(),now=self.now+2*86400)
