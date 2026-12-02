"""Native maintenance boundaries; privileged calls are modeled explicitly.

Actual APT simulation tests use isolated artificial lists/status only. They
exercise the real solver without network, package installation or host writes.
"""
from contextlib import ExitStack
import copy
import fcntl
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

from offlinewerk import native_updates as native
from offlinewerk.errors import OfflineError
from offlinewerk.config import save_config
from offlinewerk.manager import Manager
from offlinewerk.server import LocalServer
from test_storage import VolumeFixture

ROOT = Path(__file__).resolve().parents[1]
SIMULATION = ('Inst vlc [1.0] (2.0 Debian:13/trixie [amd64])\n'
              'Inst libfixture (1.0 Debian:13/trixie [amd64])\n'
              'Conf vlc (2.0 Debian:13/trixie [amd64])\n')
MAPS = {'supported': True, 'available': False, 'version': '1.0', 'installed_version': '1.0',
        'profile_sha256': 'a'*64, 'installation_verified': True}


class NativePlanParsing(unittest.TestCase):
    def test_actual_apt_c_locale_shapes_and_sorted_multiarch(self):
        values = native.parse_plan(SIMULATION + 'Inst libmulti:arm64 [2:1.0~rc1-2] (2:1.0+deb13u1 Debian:13/trixie [arm64])\n')
        self.assertEqual([x['package'] for x in values], ['libfixture', 'libmulti:arm64', 'vlc'])
        self.assertIsNone(values[0]['installed_version'])
        self.assertEqual(values[1]['candidate_version'], '2:1.0+deb13u1')

    def test_removal_own_packages_duplicate_and_unknown_install_lines_fail_closed(self):
        for value in ('Remv vlc [1.0]\n', 'Purg vlc [1.0]\n',
                      'Inst offlinewerk [0.2.0] (0.3.0 Debian:13/trixie [amd64])\n',
                      'Inst offlinewerk-app-media:arm64 [0.2.0] (0.3.0 Debian:13/trixie [arm64])\n',
                      SIMULATION + SIMULATION, 'Inst bad package command\n',
                      'Inst vlc (malicious;command Debian:13/trixie [amd64])\n'):
            with self.subTest(value=value[:60]), self.assertRaises(OfflineError): native.parse_plan(value)

    def test_metadata_size_and_installed_verification_are_bounded(self):
        with self.assertRaises(OfflineError): native.parse_plan('x'*(4*1024*1024+1))
        changes = native.parse_plan('Inst vlc [1.0] (2.0 Debian:13/trixie [amd64])')
        for output in ('vlc\tinstalled\t1.0\n', 'vlc\tunpacked\t2.0\n',
                       'vlc\tinstalled\t2.0\nvlc\tinstalled\t2.0\n', 'bad format'):
            with self.subTest(output=output), self.assertRaises(OfflineError):
                native._verify_installed(changes, lambda *a, **k: SimpleNamespace(returncode=0, stdout=output))
        native._verify_installed(changes, lambda *a, **k: SimpleNamespace(returncode=0, stdout='vlc:amd64\tinstalled\t2.0\n'))

    def test_security_options_do_not_allow_unauthenticated_insecure_or_os_major_upgrade(self):
        args = native._arguments(Path('/protected/preferences'))
        for option in ('APT::Get::AllowUnauthenticated=false', 'Acquire::AllowInsecureRepositories=false',
                       'Acquire::AllowDowngradeToInsecureRepositories=false', 'Acquire::Check-Valid-Until=true',
                       'Dir::Etc::preferences=/protected/preferences', 'Dir::Etc::preferencesparts=-',
                       'APT::Default-Release=', 'APT::Get::allow-downgrades=false',
                       'APT::Get::allow-change-held-packages=false', 'APT::Get::force-yes=false',
                       'APT::Get::AutomaticRemove=false', 'APT::Get::Purge=false',
                       'Dpkg::Options::=--force-confold'):
            self.assertIn(option, args)
        self.assertNotIn('--allow-unauthenticated', args)
        self.assertNotIn('dist-upgrade', args)
        self.assertIn('Package: offlinewerk*', native.APT_PREFERENCES)


class ToolFixture:
    """Explicit modeled APT/dpkg boundary; no tool here installs packages."""
    def __init__(self):
        self.calls = []
        self.after_download_race = False
        self.exact_extra_dependency = False
        self.install_reaches_target = True
        self.downloaded = False
        self.installed = False
        self.fail_install = False
        self.fail_catalog_refresh = False

    def __call__(self, command, **kwargs):
        self.calls.append((list(command), kwargs))
        output, code = '', 0
        if command[:2] == ['/usr/bin/dpkg', '--print-architecture']: output = 'amd64\n'
        elif command[:2] == ['/usr/bin/dpkg', '--audit']: output = ''
        elif command[:2] == ['/usr/bin/apt-mark', 'showauto']: output = 'unrelated-auto-package\n'
        elif command[0] == '/usr/bin/dpkg-query':
            version = '2.0' if self.install_reaches_target and self.installed else '1.0'
            output = f'vlc\tinstalled\t{version}\nlibfixture\tinstalled\t1.0\n'
        elif command[0] == '/usr/bin/apt-get':
            if command[-1] == 'update':
                # Models an unavailable configured index, which APT may treat
                # as a warning unless --error-on=any is explicitly requested.
                code = 100 if self.fail_catalog_refresh and '--error-on=any' in command else 0
            elif '--simulate' in command:
                output = SIMULATION
                if self.after_download_race and self.downloaded: output = output.replace('(2.0 ', '(3.0 ')
                if self.exact_extra_dependency and 'install' in command:
                    output += 'Inst unexpected (1.0 Debian:13/trixie [amd64])\n'
            elif '--download-only' in command: self.downloaded = True
            elif '--no-download' in command:
                self.installed = not self.fail_install
                code = 100 if self.fail_install else 0
        return SimpleNamespace(returncode=code, stdout=output, stderr='')


class NativeWorkerBoundaries(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root/'native'; self.state.mkdir()
        self.lock = self.root/'components/install.lock'
        self.tools = ToolFixture()
        stack = ExitStack(); self.addCleanup(stack.close)
        stack.enter_context(mock.patch.object(native, 'ROOT', self.state))
        stack.enter_context(mock.patch.object(native, 'COMMON_LOCK', self.lock))
        # Ownership is a privileged boundary. File IO, plan hashes and kernel
        # flock remain real in the caller's private temporary directory.
        stack.enter_context(mock.patch.object(native, '_secure_location', return_value=None))
        stack.enter_context(mock.patch.object(native.os, 'getuid', return_value=0))
        stack.enter_context(mock.patch.object(native, '_host_json', side_effect=self.write))
        stack.enter_context(mock.patch.object(native, '_maps_plan', return_value=copy.deepcopy(MAPS)))
        self.clock = stack.enter_context(mock.patch.object(native.time, 'time', return_value=1000))
        self.base = stack.enter_context(mock.patch.object(native, '_base', return_value='amd64'))

    @staticmethod
    def write(path, value):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(value))

    def plan(self):
        result = native.perform('check', runner=self.tools)
        self.assertEqual(result['state'], 'checked')
        return json.loads((self.state/'plan.json').read_text())

    def fail_code(self, code, function, *args, **kwargs):
        with self.assertRaises(OfflineError) as error: function(*args, **kwargs)
        self.assertEqual(error.exception.code, code)

    def test_plan_is_bound_to_exact_contents_and_success_uses_exact_versions(self):
        plan = self.plan()
        payload = {k:v for k,v in plan.items() if k != 'id'}
        self.assertEqual(plan['id'], hashlib.sha256(native._canonical(payload)).hexdigest())
        result = native.perform('apply-system', plan['id'], runner=self.tools)
        self.assertEqual(result['state'], 'completed')
        actual = [c for c,k in self.tools.calls if '--no-download' in c]
        self.assertEqual(len(actual), 1)
        self.assertEqual(actual[0][-3:], ['install', 'libfixture=1.0', 'vlc=2.0'])
        self.assertNotIn('upgrade', actual[0])
        self.assertIn(['/usr/bin/apt-mark', 'auto', 'libfixture'], [c for c,k in self.tools.calls])
        self.assertFalse((self.state/'plan.json').exists())
        self.assertTrue(any(c[0] == '/usr/bin/dpkg-query' for c,k in self.tools.calls))

    def test_expired_modified_or_architecture_changed_plan_never_installs(self):
        for alteration in ('expired', 'changed-bytes', 'architecture'):
            with self.subTest(alteration=alteration):
                self.tools = ToolFixture(); self.clock.return_value = 1000
                plan = self.plan()
                if alteration == 'expired': self.clock.return_value = plan['expires_at']
                elif alteration == 'changed-bytes':
                    plan['system'][0]['candidate_version'] = '99.0'; self.write(self.state/'plan.json', plan)
                else: self.base.return_value = 'arm64'
                self.fail_code('native_plan_stale', native.perform, 'apply-system', plan['id'], runner=self.tools)
                self.assertFalse(self.tools.installed)
                self.assertEqual(json.loads((self.state/'status.json').read_text())['state'], 'failed')
                self.base.return_value = 'amd64'

    def test_download_race_or_added_dependency_blocks_before_install(self):
        for kind in ('after_download_race', 'exact_extra_dependency'):
            with self.subTest(kind=kind):
                self.tools = ToolFixture()
                plan = self.plan(); setattr(self.tools, kind, True)
                self.fail_code('native_plan_stale', native.perform, 'apply-system', plan['id'], runner=self.tools)
                self.assertFalse(self.tools.installed)
                self.assertFalse(any('--no-download' in c for c,k in self.tools.calls))

    def test_zero_exit_with_unchanged_version_and_nonzero_tool_exit_are_failures(self):
        for kind, code in (('install_reaches_target', 'native_verification_failed'), ('fail_install', 'native_tool_failed')):
            with self.subTest(kind=kind):
                self.tools = ToolFixture(); plan = self.plan()
                setattr(self.tools, kind, kind == 'fail_install')
                self.fail_code(code, native.perform, 'apply-system', plan['id'], runner=self.tools)
                self.assertEqual(json.loads((self.state/'status.json').read_text())['state'], 'failed')
                self.assertTrue((self.state/'plan.json').exists())

    def test_partial_catalog_refresh_cannot_create_a_fresh_plan_or_claim_checked(self):
        self.tools.fail_catalog_refresh = True
        self.fail_code('native_tool_failed', native.perform, 'check', runner=self.tools)
        self.assertFalse((self.state/'plan.json').exists())
        self.assertEqual(json.loads((self.state/'status.json').read_text())['state'], 'failed')
        self.assertTrue(any(c[-2:] == ['--error-on=any', 'update'] for c, k in self.tools.calls))
        self.assertFalse(any('--simulate' in c for c, k in self.tools.calls))

    def test_missing_optional_maps_cannot_claim_successful_installation(self):
        maps = {'supported': False, 'available': False, 'version': None, 'installed_version': None,
                'profile_sha256': None, 'installation_verified': False}
        with mock.patch.object(native, '_maps_plan', return_value=maps):
            plan = self.plan()
            self.fail_code('native_maps_unavailable', native.perform, 'apply-maps', plan['id'], runner=self.tools)
        self.assertEqual(json.loads((self.state/'status.json').read_text())['state'], 'failed')
        self.assertFalse(any(c[0] == '/usr/bin/python3' for c, k in self.tools.calls))

    def test_real_shared_flock_excludes_other_updates(self):
        self.lock.parent.mkdir(parents=True)
        with self.lock.open('a+') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.fail_code('busy', native.perform, 'check', runner=self.tools)
        self.assertEqual(self.tools.calls, [])

    def test_status_omits_internal_extra_fields_and_preserves_expiry(self):
        plan = self.plan(); plan['private_note'] = 'NEVER-EXPOSE'
        self.write(self.state/'plan.json', plan)
        self.write(self.state/'status.json', {'state':'checked', 'internal_path':'SECRET-PATH'})
        self.clock.return_value = plan['expires_at']
        value = native.status()
        self.assertTrue(value['plan']['expired'])
        self.assertNotIn('NEVER-EXPOSE', json.dumps(value)); self.assertNotIn('SECRET-PATH', json.dumps(value))

    def test_corrupt_plan_types_are_unavailable_not_an_uncaught_status_failure(self):
        plan = self.plan(); plan['expires_at'] = 'not-a-timestamp'
        self.write(self.state/'plan.json', plan)
        result = native.status()
        self.assertEqual(result['state'], 'unavailable')
        self.assertIsNone(result['plan'])


class NativePrivilegeAndMaps(unittest.TestCase):
    def test_fixed_system_service_survives_user_session_and_never_uses_scope_or_shell(self):
        runner = mock.Mock(return_value=SimpleNamespace(returncode=0, stdout=''))
        with mock.patch.object(native.os, 'getuid', return_value=0):
            native.launch('apply-system', 'a'*64, runner=runner)
        args = runner.call_args.args[0]
        self.assertIn('--unit=offlinewerk-native-maintenance', args)
        self.assertIn('--property=TimeoutStopSec=infinity', args)
        self.assertNotIn('--user', args); self.assertNotIn('--scope', args)
        self.assertEqual(args[-6:], ['-I', '-m', 'offlinewerk.native_updates', '--worker', 'apply-system', 'a'*64])
        self.assertEqual(runner.call_args.kwargs['env'], native.ENVIRONMENT)
        with mock.patch.object(native.os, 'getuid', return_value=1000):
            with self.assertRaises(OfflineError): native.launch('check', runner=runner)

    def test_ui_handoff_escapes_manager_no_new_privileges_and_still_requires_pkexec(self):
        with mock.patch.object(native.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as run, \
             mock.patch.object(native, 'status', return_value={'state':'checked'}):
            native.request('check')
        args = run.call_args.args[0]
        self.assertEqual(args[:2], ['/usr/bin/systemd-run', '--user'])
        self.assertEqual(args[-3:], ['/usr/bin/pkexec', native.HELPER, 'check'])
        self.assertNotIn('shell', run.call_args.kwargs)
        with mock.patch.object(native.subprocess, 'run', return_value=SimpleNamespace(returncode=126)):
            with self.assertRaises(OfflineError): native.request('check')

    def test_arbitrary_commands_plan_ids_profiles_and_releases_cannot_reach_runner(self):
        for action, plan in (('dist-upgrade', None), ('apply-system', '--allow-unauthenticated'),
                             ('apply-maps', '../profile'), ('apply-system', 'A'*64), ('apply-system', None)):
            with self.subTest(action=action,plan=plan), mock.patch.object(native.subprocess, 'run') as run:
                with self.assertRaises(OfflineError): native.request(action, plan)
                run.assert_not_called()

    def test_maps_receipt_alone_cannot_claim_actual_installation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); profile = root/'comaps-amd64.json'; script = root/'installer.py'
            value = {'ref':'app/example/amd64/stable','ostree_commit':'a'*64,'app_version':'1.0',
                     'runtime_components':[{'ref':'runtime/example/amd64/stable','ostree_commit':'b'*64}]}
            profile.write_text(json.dumps(value))
            receipt = root/'receipt.json'; receipt.write_text(json.dumps({**value,'signatures_verified':True}))
            actual = root/'actual.json'; actual.write_text(json.dumps({value['ref']:'c'*64,value['runtime_components'][0]['ref']:'b'*64}))
            script.write_text('import json\nfrom pathlib import Path\nRECEIPT=Path('+repr(str(receipt))+')\n'
                'def load_profile(path): return json.loads(path.read_text()),None,None\n'
                'def existing_info(ref,flag): return json.loads(Path('+repr(str(actual))+').read_text()).get(ref)\n')
            with mock.patch.object(native,'MAP_SCRIPT',script), mock.patch.object(native,'PROFILES',root), \
                 mock.patch.object(native,'_secure_location',return_value=None):
                self.assertTrue(native._maps_plan('amd64')['available'])
                self.assertFalse(native._maps_plan('amd64')['installation_verified'])
                actual.write_text(json.dumps({value['ref']:'a'*64,value['runtime_components'][0]['ref']:'b'*64}))
                self.assertTrue(native._maps_plan('amd64')['installation_verified'])
                self.assertFalse(native._maps_plan('amd64')['available'])
                profile.unlink()
                self.assertFalse(native._maps_plan('amd64')['supported'])


@unittest.skipUnless(Path('/usr/bin/apt-get').is_file() and Path('/usr/bin/apt-cache').is_file(), 'actual APT solver unavailable')
class ActualNativeAptSolver(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for p in ('etc/apt/empty', 'var/lib/apt/lists/partial', 'var/lib/dpkg', 'var/cache/apt/archives/partial'):
            (self.root/p).mkdir(parents=True,exist_ok=True)
        (self.root/'etc/apt/sources.list').write_text('deb https://fixture.invalid/debian trixie main\ndeb https://fixture.invalid/debian forky main\n')
        self.preferences = self.root/'etc/apt/preferences'; self.preferences.write_text(native.APT_PREFERENCES)
        installed = ''
        for name, version in (('vlc','1.0'),('offlinewerk','0.2.0'),('offlinewerk-app-media','0.2.0')):
            installed += f'Package: {name}\nStatus: install ok installed\nPriority: optional\nSection: misc\nInstalled-Size: 1\nMaintainer: Fixture <fixture@example.invalid>\nArchitecture: amd64\nVersion: {version}\nDescription: fixture\n\n'
        self.status = self.root/'var/lib/dpkg/status'; self.status.write_text(installed)
        for suite, version in (('trixie','2.0'),('forky','99.0')):
            prefix = self.root/'var/lib/apt/lists'/('fixture.invalid_debian_dists_'+suite)
            Path(str(prefix)+'_Release').write_text(f'Origin: Debian\nLabel: Debian\nSuite: {suite}\nCodename: {suite}\nVersion: 13\nArchitectures: amd64\nComponents: main\n')
            records = ''
            for name in ('vlc','offlinewerk','offlinewerk-app-media'):
                ver = version if name == 'vlc' else '0.3.0'
                records += f'Package: {name}\nVersion: {ver}\nArchitecture: amd64\nMaintainer: Fixture <fixture@example.invalid>\nFilename: pool/{name}_{ver}_amd64.deb\nSize: 1\nSHA256: '+('a'*64)+'\nDescription: fixture\n\n'
            Path(str(prefix)+'_main_binary-amd64_Packages').write_text(records)
        self.config = self.root/'config'
        self.config.write_text(f'Dir "{self.root}";\nDir::State::status "{self.status}";\nDir::Etc::parts "empty";\nDir::Etc::main "empty.conf";\nDir::Etc::preferencesparts "empty";\nAPT::Architecture "amd64";\nAPT::Architectures {{ "amd64"; }};\n')
        (self.root/'etc/apt/empty.conf').write_text('')
        self.environment = {'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C','APT_CONFIG':str(self.config)}

    def solve(self):
        before = self.status.read_bytes()
        args = native._arguments(self.preferences) + ['--simulate','--no-remove','--with-new-pkgs','upgrade']
        result = subprocess.run(args,capture_output=True,text=True,env=self.environment,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(self.status.read_bytes(),before)
        self.assertFalse(list((self.root/'var/cache/apt/archives').glob('*.deb')))
        return native.parse_plan(result.stdout)

    def test_real_solver_selects_trixie_and_blocks_unsigned_component_channel_and_next_os(self):
        self.assertEqual(self.solve(),[{'package':'vlc','installed_version':'1.0','candidate_version':'2.0'}])

    def test_host_default_release_cannot_override_the_supported_os_boundary(self):
        with self.config.open('a') as stream: stream.write('APT::Default-Release "forky";\n')
        self.assertEqual(self.solve(),[{'package':'vlc','installed_version':'1.0','candidate_version':'2.0'}])

    def test_supported_security_updates_are_not_shadowed_by_target_release_priority(self):
        with (self.root/'etc/apt/sources.list').open('a') as stream:
            stream.write('deb https://fixture.invalid/debian-security trixie-security main\n')
        prefix = self.root/'var/lib/apt/lists/fixture.invalid_debian-security_dists_trixie-security'
        Path(str(prefix)+'_Release').write_text('Origin: Debian\nLabel: Debian-Security\nSuite: trixie-security\nCodename: trixie-security\nVersion: 13\nArchitectures: amd64\nComponents: main\n')
        Path(str(prefix)+'_main_binary-amd64_Packages').write_text('Package: vlc\nVersion: 3.0\nArchitecture: amd64\nMaintainer: Fixture <fixture@example.invalid>\nFilename: pool/vlc_3.0_amd64.deb\nSize: 1\nSHA256: '+('b'*64)+'\nDescription: fixture\n')
        with self.config.open('a') as stream: stream.write('APT::Default-Release "trixie";\n')
        self.assertEqual(self.solve(),[{'package':'vlc','installed_version':'1.0','candidate_version':'3.0'}])


class NativeHTTPBoundaries(VolumeFixture):
    def setUp(self):
        super().setUp()
        host = self.base/'host.json'; save_config(self.storage,host)
        self.manager = Manager(host,storage_factory=lambda:self.storage,volumes=lambda:[])
        self.server = LocalServer(0,self.manager,'native-acceptance-fixture-token')
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()
        self.addCleanup(self.close)

    def close(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3)

    def request(self,path,body=None,token=True,extra=None):
        headers = {'X-Offlinewerk-Token':self.server.token} if token else {}
        if body is not None: headers['Content-Type']='application/json'
        headers.update(extra or {})
        client=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            client.request('POST' if body is not None else 'GET',path,
                           body=json.dumps(body) if body is not None else None,headers=headers)
            response=client.getresponse(); return response.status,response.read()
        finally: client.close()

    def test_native_mutations_keep_real_token_origin_host_and_body_boundaries(self):
        with mock.patch.object(native,'request',return_value={'ok':True}) as privilege, \
             mock.patch.object(self.manager,'start_action',side_effect=lambda kind,callback:{'accepted':True,'result':callback()}):
            self.assertEqual(self.request('/api/native-updates/check',{},token=False)[0],403)
            for headers in ({'Origin':'https://evil.invalid'},{'Host':'evil.invalid'},{'Sec-Fetch-Site':'cross-site'}):
                self.assertEqual(self.request('/api/native-updates/check',{},extra=headers)[0],403)
            self.assertEqual(self.request('/api/native-updates/check',{'command':'apt-get dist-upgrade'})[0],400)
            privilege.assert_not_called()
            self.assertEqual(self.request('/api/native-updates/check',{})[0],202)
            privilege.assert_called_once_with('check',None)

    def test_status_is_authenticated_and_returns_no_command_controls(self):
        with mock.patch.object(native,'status',return_value={'state':'not_checked','authorization_required':True}):
            self.assertEqual(self.request('/api/native-updates/status',token=False)[0],403)
            code,body=self.request('/api/native-updates/status')
            self.assertEqual(code,200)
            self.assertTrue(json.loads(body)['authorization_required'])

    def test_invalid_plan_is_refused_before_any_job_or_quiesce(self):
        with mock.patch.object(self.manager,'start_action') as job:
            for value in (None, '', 'not-a-plan', ['a'*64], {'command':'anything'}):
                with self.subTest(value=value):
                    code,_ = self.request('/api/native-updates/apply-system', {'plan_id':value})
                    self.assertEqual(code,400)
            job.assert_not_called()


if __name__ == '__main__':
    unittest.main()
