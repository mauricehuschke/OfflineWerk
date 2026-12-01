"""Exercise the authenticated reader and the component activation review boundary."""
import json
from pathlib import Path
import time
import unittest
from unittest import mock

import test_components
import test_platform_http
from offlinewerk.errors import OfflineError


class InstructionHTTPIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_platform_http.PlatformHTTPTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.request = self.fixture.request

    def test_explicit_install_and_versioned_practice_persist(self):
        self.assertEqual(self.request('/api/platform/migrate', {})[0], 200)
        self.assertEqual(self.request('/api/instructions/install-bundled', {'unexpected': True})[0], 400)
        self.assertEqual(self.request('/api/instructions/install-bundled', {})[0], 202)
        for _ in range(200):
            job = self.request('/api/status')[1]['job']
            if not job['running']:
                break
            time.sleep(.01)
        self.assertFalse(job['running'])
        self.assertIsNone(job['error'])
        catalog = self.request('/api/instructions/catalog?app=preparedness&lang=en')[1]
        self.assertEqual(len(catalog['packs']), 1)
        pack = catalog['packs'][0]
        lesson_id = pack['lessons'][0]['id']
        route = f"/api/instructions/lesson?component={pack['id']}&lesson={lesson_id}&lang=en"
        code, lesson = self.request(route)
        self.assertEqual(code, 200)
        payload = {'component': pack['id'], 'lesson': lesson_id, 'expected_revision': 0,
                   'data': {'completed_steps': [lesson['steps'][0]['id']], 'checked_items': [],
                            'answers': {}, 'note': '<script>literal personal record</script>'}}
        self.assertEqual(self.request('/api/instructions/progress', payload)[0], 200)
        current = self.request(route)[1]['progress']
        self.assertEqual(current['revision'], 1)
        self.assertEqual(current['data']['note'], payload['data']['note'])
        self.assertEqual(self.request('/api/instructions/progress', payload)[0], 409)
        self.assertEqual(self.request('/api/instructions/catalog?app=first-aid&lang=en')[1]['packs'], [])
        applications = {app['id']: app for app in self.request('/api/apps')[1]['apps']}
        self.assertEqual(applications['preparedness']['content_readiness'], 'ready')
        self.assertEqual(applications['first-aid']['content_readiness'], 'not_installed')

    def test_authentication_missing_disk_and_emergency_information(self):
        self.assertEqual(self.request('/api/instructions/emergency', token=False)[0], 403)
        self.fixture.missing = True
        code, value = self.request('/api/instructions/emergency?lang=de')
        self.assertEqual(code, 200)
        self.assertEqual(value['number'], '112')
        self.assertFalse(value['clinical_pack_included'])
        self.assertEqual(self.request('/api/instructions/catalog?app=preparedness')[1]['code'], 'volume_missing')


class InstructionActivationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_components.ComponentsTests('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_valid_transport_signature_cannot_activate_unapproved_clinical_content(self):
        f = self.fixture
        pack = json.loads((Path(__file__).resolve().parents[1] / 'catalogs/instructions/preparedness-basics.json').read_text())
        pack.update(id='guide-clinical-test-fixture', app_id='first-aid', safety_class='clinical')
        pack['clinical_context'] = {key: {'en': 'Synthetic test scope only', 'de': 'Nur synthetischer Testumfang'}
                                    for key in ('audience', 'jurisdiction', 'population', 'source_edition')}
        f.item.update(id=pack['id'], app_id='first-aid', version=pack['version'])
        f.make_payload({'pack.json': json.dumps(pack)})
        f.sign()
        for action in (lambda: f.updater.inspect_bundle(f.bundle),
                       lambda: f.updater.apply_bundle(f.bundle),
                       lambda: f.updater._activate_content(f.item, f.bundle/'pack.zip', 'test-activation')):
            with self.assertRaises(OfflineError) as error:
                action()
            self.assertEqual(error.exception.code, 'clinical_review_required')
        self.assertFalse(f.store.safe_path('apps/first-aid/packs/'+pack['id']+'/active.json').exists())

    def test_activation_rechecks_review_after_transport_inspection(self):
        f = self.fixture
        raw = (Path(__file__).resolve().parents[1] / 'catalogs/instructions/preparedness-basics.json').read_bytes()
        pack = json.loads(raw)
        f.item.update(id=pack['id'], app_id=pack['app_id'], version=pack['version'])
        f.make_payload({'pack.json': raw})
        f.sign()
        calls = []
        from offlinewerk.instructions import validate_instruction_payload
        def review(*args, **kwargs):
            calls.append(args[0]['id'])
            if len(calls) > 1:
                raise OfflineError('Review withdrawn during update', 'clinical_review_required')
            return validate_instruction_payload(*args, **kwargs)
        with mock.patch('offlinewerk.instructions.validate_instruction_payload', side_effect=review):
            with self.assertRaises(OfflineError) as error:
                f.updater.apply_bundle(f.bundle)
        self.assertEqual(error.exception.code, 'clinical_review_required')
        self.assertEqual(calls, [pack['id'], pack['id']])
        self.assertFalse(f.store.safe_path('apps/'+pack['app_id']+'/packs/'+pack['id']+'/active.json').exists())
