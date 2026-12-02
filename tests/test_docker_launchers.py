"""Host launcher contracts with a command-capturing fake Docker, never a daemon.

PowerShell execution tests are explicitly skipped when PowerShell is absent.
No test here establishes Docker Desktop, mount, nspawn, or image-build support.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASH = shutil.which('bash') if os.name != 'nt' else None
POWERSHELL = shutil.which('pwsh') or (shutil.which('powershell') if os.name == 'nt' else None)
EXPORTED = ('BUILD_TARGET', 'DEBIAN_IMAGE', 'OFFLINEWERK_TARGET', 'OFFLINEWERK_RUN_ID',
            'OFFLINEWERK_DOCKER_PLATFORM', 'OFFLINEWERK_HOST_UID', 'OFFLINEWERK_HOST_GID',
            'OFFLINEWERK_BUILDER_IMAGE_ID', 'DOCKER_CONTEXT')

FAKE_DOCKER = '''import json,os,sys
args=sys.argv[1:]
keys=%r
with open(os.environ['FAKE_DOCKER_LOG'],'a',encoding='utf-8') as log:
 log.write(json.dumps({'argv':args,'env':{k:os.environ.get(k,'') for k in keys}})+'\\n')
if args==['context','show']:
 print(os.environ.get('FAKE_CONTEXT','default'))
elif args[:2]==['context','inspect']:
 print(os.environ.get('FAKE_ENDPOINT','unix:///var/run/docker.sock'))
elif args[:1]==['version']:
 print(os.environ.get('FAKE_SERVER','linux amd64'))
 sys.exit(int(os.environ.get('FAKE_SERVER_EXIT','0')))
elif args==['compose','version']:
 print('Docker Compose version v2.fake')
elif args[:2]==['image','inspect']:
 arch=os.environ.get('FAKE_IMAGE_ARCH','arm64' if os.environ.get('BUILD_TARGET')=='raspberrypi-arm64' else 'amd64')
 print(os.environ.get('FAKE_IMAGE_ID','sha256:'+'1'*64)+' linux '+arch)
 sys.exit(int(os.environ.get('FAKE_IMAGE_EXIT','0')))
elif args[:1]==['compose'] and 'run' in args:
 print('fake container action')
 sys.exit(int(os.environ.get('FAKE_RUN_EXIT','0')))
elif args[:1]==['compose'] and 'build' in args:
 print('fake builder build')
 sys.exit(int(os.environ.get('FAKE_BUILD_EXIT','0')))
else:
 print('Unexpected Docker invocation: '+repr(args),file=sys.stderr)
 sys.exit(97)
''' % (EXPORTED,)


class LauncherFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='offlinewerk launchers ')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.repo = self.directory/'project with spaces'
        (self.repo/'scripts').mkdir(parents=True)
        for name in ('build-docker.sh', 'Build-OfflineWerkDocker.ps1'):
            shutil.copyfile(ROOT/'scripts'/name, self.repo/'scripts'/name)
        (self.repo/'docker-compose.build.yml').write_text('services:\n  builder: {}\n')
        self.bin = self.directory/'fake bin'
        self.bin.mkdir()
        self.log = self.directory/'calls.jsonl'
        fake = self.bin/'docker-fake.py'
        fake.write_text(FAKE_DOCKER)
        if os.name == 'nt':
            (self.bin/'docker.cmd').write_text('@echo off\n"'+sys.executable+'" "'+str(fake)+'" %*\nexit /b %errorlevel%\n')
        else:
            executable = self.bin/'docker'
            executable.write_text('#!'+sys.executable+'\n'+FAKE_DOCKER)
            executable.chmod(0o755)
            fake_id = self.bin/'id'
            fake_id.write_text('#!'+sys.executable+'''\nimport os,subprocess,sys
key='FAKE_HOST_UID' if sys.argv[1:] == ['-u'] else 'FAKE_HOST_GID'
if key in os.environ: print(os.environ[key])
else: sys.exit(subprocess.call(['/usr/bin/id',*sys.argv[1:]]))
''')
            fake_id.chmod(0o755)
        self.env = {k:v for k,v in os.environ.items()
                    if k not in (*EXPORTED, 'DOCKER_HOST', 'SUDO_UID', 'SUDO_GID', 'DOCKER_DEFAULT_PLATFORM')}
        self.env.update(PATH=str(self.bin)+os.pathsep+os.environ.get('PATH',''), FAKE_DOCKER_LOG=str(self.log))

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def invoke(self, arguments=(), extra=None, powershell=False):
        command = ([POWERSHELL, '-NoLogo', '-NoProfile', '-File', str(self.repo/'scripts/Build-OfflineWerkDocker.ps1')]
                   if powershell else [BASH, str(self.repo/'scripts/build-docker.sh')])
        return subprocess.run(command+list(arguments), env={**self.env, **(extra or {})},
                              cwd=self.directory, text=True, capture_output=True, timeout=20)

    def container_calls(self):
        return [c for c in self.calls() if c['argv'][0]=='compose' and 'run' in c['argv']]


@unittest.skipUnless(BASH, 'Bash POSIX execution is unavailable')
class BashDockerLauncher(LauncherFixture):
    def test_explicit_public_trust_and_sources_are_readonly_bind_inputs(self):
        policy = self.directory/'public key policy.json'
        policy.write_text('{"public_only":true}')
        sources = self.directory/'runtime source inputs'
        sources.mkdir()
        (sources/'receipt.json').write_text('{}')
        result = self.invoke(['--update-trust',str(policy),'--runtime-sources',str(sources)])
        self.assertEqual(result.returncode,0,result.stderr)
        argv = self.container_calls()[0]['argv']
        self.assertIn(str(policy)+':/inputs/components-trust.json:ro',argv)
        self.assertIn(str(sources)+':/inputs/runtime-sources:ro',argv)
        self.assertEqual(argv[-6:], ['builder','build','--update-trust','/inputs/components-trust.json','--runtime-sources','/inputs/runtime-sources'])

    def test_missing_optional_input_fails_before_docker_and_plan_stays_readonly(self):
        missing = self.directory/'not supplied.json'
        result = self.invoke(['--update-trust',str(missing)])
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(self.calls(),[])
        self.assertFalse((self.repo/'dist').exists())
        plan = self.invoke(['--plan','--update-trust',str(missing)])
        self.assertEqual(plan.returncode,0,plan.stderr)
        self.assertEqual(self.calls(),[])

    def test_plan_never_calls_docker_or_creates_output(self):
        result = self.invoke(['--plan', '--target', 'raspberrypi-arm64'])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.repo/'dist').exists())
        self.assertIn('Nur Hostplan', result.stdout)
        self.assertIn('linux/arm64', result.stdout)
        self.assertIn('debian:trixie-slim', result.stdout)

    def test_spaces_exact_arrays_and_image_identity_reach_container(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        run = self.container_calls()[0]
        argv, env = run['argv'], run['env']
        self.assertEqual(argv[argv.index('--project-directory')+1], str(self.repo))
        self.assertEqual(argv[argv.index('--file')+1], str(self.repo/'docker-compose.build.yml'))
        self.assertEqual(argv[argv.index('--project-name')+1], 'offlinewerk-build')
        self.assertEqual(argv[-2:], ['builder', 'build'])
        self.assertIn('--rm', argv)
        self.assertIn('--no-deps', argv)
        self.assertEqual(env['OFFLINEWERK_BUILDER_IMAGE_ID'], 'sha256:'+'1'*64)
        self.assertEqual(env['OFFLINEWERK_DOCKER_PLATFORM'], 'linux/amd64')
        self.assertEqual(env['OFFLINEWERK_HOST_UID'], str(os.getuid()))
        self.assertRegex(env['OFFLINEWERK_RUN_ID'], r'^\d{8}T\d{6}Z-pc-amd64-[a-f0-9]{16}$')
        self.assertLessEqual(len(env['OFFLINEWERK_RUN_ID']), 64)
        self.assertEqual(argv[argv.index('--name')+1], 'offlinewerk-build-'+env['OFFLINEWERK_RUN_ID'])
        build = next(c for c in self.calls() if c['argv'][0]=='compose' and 'build' in c['argv'] and 'run' not in c['argv'])
        self.assertEqual(build['argv'][-3:], ['build', '--pull', 'builder'])
        self.assertTrue((self.repo/'dist/docker').is_dir())
        self.assertFalse(any('prune' in c['argv'] or 'down' in c['argv'] or c['argv'][:1]==['volume'] for c in self.calls()))

    def test_check_arm64_uses_native_target_and_never_claims_an_iso(self):
        result = self.invoke(['--target', 'raspberrypi-arm64', '--check'], {'FAKE_SERVER':'linux arm64', 'DOCKER_DEFAULT_PLATFORM':'linux/amd64'})
        self.assertEqual(result.returncode, 0, result.stderr)
        run = self.container_calls()[0]
        self.assertEqual(run['argv'][-1], 'check')
        self.assertEqual(run['env']['BUILD_TARGET'], 'raspberrypi-arm64')
        self.assertEqual(run['env']['OFFLINEWERK_DOCKER_PLATFORM'], 'linux/arm64')
        self.assertIn('Kein Distributionsabbild gebaut', result.stdout)

    def test_existing_outputs_survive_and_each_invocation_gets_new_id(self):
        previous = self.repo/'dist/docker/previous/download'
        previous.mkdir(parents=True)
        sentinel = previous/'existing.iso'
        sentinel.write_bytes(b'old release')
        for _ in range(2):
            self.assertEqual(self.invoke(['--check']).returncode, 0)
        ids = [c['env']['OFFLINEWERK_RUN_ID'] for c in self.container_calls()]
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(sentinel.read_bytes(), b'old release')

    def test_remote_context_precedence_and_direct_remote_host_fail_early(self):
        result = self.invoke(extra={'DOCKER_CONTEXT':'remote','DOCKER_HOST':'unix:///local.sock','FAKE_ENDPOINT':'ssh://example.invalid'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls()[0]['argv'][:3], ['context','inspect','remote'])
        self.assertEqual(len(self.calls()), 1)
        self.assertFalse((self.repo/'dist').exists())
        self.log.unlink()
        result = self.invoke(extra={'DOCKER_HOST':'tcp://127.0.0.1:2375'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])

    def test_local_docker_desktop_pipe_is_permitted_but_remote_named_pipe_is_not(self):
        result = self.invoke(['--check'], {'FAKE_ENDPOINT':'npipe:////./pipe/dockerDesktopLinuxEngine'})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.log.unlink()
        result = self.invoke(['--check'], {'FAKE_ENDPOINT':'npipe:////remote/pipe/docker_engine'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.container_calls(), [])

    def test_windows_engine_and_cross_architecture_fail_before_build(self):
        for server in ('windows amd64', 'linux arm64', 'linux amd64\nlinux arm64'):
            with self.subTest(server=server):
                if self.log.exists(): self.log.unlink()
                result = self.invoke(extra={'FAKE_SERVER':server})
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(any(c['argv'][0]=='compose' for c in self.calls()))
        self.assertFalse((self.repo/'dist').exists())

    def test_builder_failure_preserves_exit_code_and_does_not_run_container(self):
        result = self.invoke(extra={'FAKE_BUILD_EXIT':'17'})
        self.assertEqual(result.returncode, 17)
        self.assertEqual(self.container_calls(), [])
        self.assertFalse(any(c['argv'][:2]==['image','inspect'] for c in self.calls()))
        self.assertNotIn('erfolgreich beendet', result.stdout)

    def test_container_failure_preserves_exit_code(self):
        result = self.invoke(extra={'FAKE_RUN_EXIT':'23'})
        self.assertEqual(result.returncode, 23)
        self.assertEqual(len(self.container_calls()), 1)
        self.assertNotIn('erfolgreich beendet', result.stdout)

    def test_wrong_builder_image_blocks_container_start(self):
        result = self.invoke(extra={'FAKE_IMAGE_ARCH':'arm64'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.container_calls(), [])

    def test_sudo_preserves_original_linux_output_owner(self):
        result = self.invoke(['--check'], {'FAKE_HOST_UID':'0','FAKE_HOST_GID':'0','SUDO_UID':'1001','SUDO_GID':'1002'})
        self.assertEqual(result.returncode, 0, result.stderr)
        env = self.container_calls()[0]['env']
        self.assertEqual((env['OFFLINEWERK_HOST_UID'], env['OFFLINEWERK_HOST_GID']), ('1001','1002'))

    def test_invalid_or_conflicting_flags_do_not_touch_docker(self):
        for args in (['--plan','--check'], ['--target','armhf'], ['--target'], ['--debian-image','bad\nimage'], ['--unknown']):
            with self.subTest(args=args):
                result = self.invoke(args)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.calls(), [])
        self.assertFalse((self.repo/'dist').exists())


@unittest.skipUnless(POWERSHELL, 'PowerShell unavailable: Windows/PowerShell execution not verified here')
class PowerShellDockerLauncher(LauncherFixture):
    def test_public_trust_and_runtime_sources_are_forwarded_as_readonly_binds(self):
        policy = self.directory/'public policy.json'
        policy.write_text('{"public_only":true}')
        sources = self.directory/'runtime source inputs'
        sources.mkdir()
        (sources/'receipt.json').write_text('{}')
        result = self.invoke(['-UpdateTrust',str(policy),'-RuntimeSources',str(sources)],powershell=True)
        self.assertEqual(result.returncode,0,result.stderr)
        argv = self.container_calls()[0]['argv']
        self.assertIn(str(policy)+':/inputs/components-trust.json:ro',argv)
        self.assertIn(str(sources)+':/inputs/runtime-sources:ro',argv)
        self.assertEqual(argv[-6:], ['builder','build','--update-trust','/inputs/components-trust.json','--runtime-sources','/inputs/runtime-sources'])

    def test_plan_without_docker_or_output_writes(self):
        result = self.invoke(['-Plan','-Target','raspberrypi-arm64'], powershell=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [])
        self.assertFalse((self.repo/'dist').exists())
        self.assertIn('linux/arm64', result.stdout)

    def test_space_paths_check_action_and_native_platform(self):
        result = self.invoke(['-Check'], powershell=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        run = self.container_calls()[0]
        self.assertEqual(run['argv'][run['argv'].index('--project-directory')+1], str(self.repo))
        self.assertEqual(run['argv'][-2:], ['builder','check'])
        self.assertEqual(run['env']['OFFLINEWERK_BUILDER_IMAGE_ID'], 'sha256:'+'1'*64)
        if os.name == 'nt':
            self.assertEqual((run['env']['OFFLINEWERK_HOST_UID'], run['env']['OFFLINEWERK_HOST_GID']), ('',''))

    def test_docker_failure_codes_are_not_swallowed(self):
        for environment, code, runs in (({'FAKE_BUILD_EXIT':'17'},17,0), ({'FAKE_RUN_EXIT':'23'},23,1)):
            with self.subTest(code=code):
                if self.log.exists(): self.log.unlink()
                result = self.invoke(extra=environment, powershell=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(len(self.container_calls()), runs)

    def test_cross_architecture_and_remote_context_are_rejected(self):
        for environment in ({'FAKE_SERVER':'linux arm64'}, {'FAKE_ENDPOINT':'ssh://example.invalid'}):
            with self.subTest(environment=environment):
                if self.log.exists(): self.log.unlink()
                result = self.invoke(extra=environment, powershell=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.container_calls(), [])


if __name__ == '__main__':
    unittest.main()
