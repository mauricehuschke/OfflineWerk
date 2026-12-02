"""Packaged terminal assistant for rclone's non-interactive config protocol.

OAuth always uses the headless flow. Answers travel through a private child
environment, never argv. No RC listener or default browser is launched.
"""
from __future__ import annotations

import argparse
import configparser
import getpass
import io
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time
from types import SimpleNamespace

from .errors import OfflineError
from .vault import _runtime_root

MAX_RESPONSE=1024**2


def bounded_run(command, **kwargs):
    timeout=kwargs.pop('timeout'); kwargs.pop('check',None)
    child=subprocess.Popen(command,**kwargs)
    selector=selectors.DefaultSelector(); output=bytearray()
    try:
        selector.register(child.stdout,selectors.EVENT_READ)
        os.set_blocking(child.stdout.fileno(),False)
        deadline=time.monotonic()+timeout
        while selector.get_map():
            if time.monotonic()>deadline: raise subprocess.TimeoutExpired('rclone setup',timeout)
            for key,_ in selector.select(0.25):
                data=os.read(key.fileobj.fileno(),65536)
                if not data: selector.unregister(key.fileobj); continue
                output.extend(data)
                if len(output)>MAX_RESPONSE: raise OfflineError('Configuration response exceeds its limit.','setup_protocol')
        code=child.wait(timeout=max(1,deadline-time.monotonic()))
        return SimpleNamespace(returncode=code,stdout=bytes(output))
    finally:
        selector.close()
        if child.poll() is None:
            child.terminate()
            try: child.wait(timeout=3)
            except subprocess.TimeoutExpired: child.kill(); child.wait(timeout=3)
        child.stdout.close()


def _display(value):
    return ''.join(char for char in str(value) if char in '\n\t' or ord(char)>=32 and not 127<=ord(char)<=159)


def _value(value):
    if value is True: return 'true'
    if value is False: return 'false'
    return '' if value is None else str(value)


def configure(config, remote, provider, cache, *, prompt=input, password=getpass.getpass,
              write=print, run=bounded_run, executable='/usr/bin/rclone'):
    # Import from installed SSD modules; no providers or executable code on HDD.
    from .connectors import provider_registry
    spec=provider_registry().get(provider)
    if not spec or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}',remote):
        raise OfflineError('Unknown setup provider or remote.','invalid_config')
    german=os.environ.get('LANG','').lower().startswith('de')
    def local(en,de): return de if german else en
    write(local('OfflineWerk cloud setup — manual authorization only.','OfflineWerk-Cloud-Einrichtung — nur manuelle Autorisierung.'))
    write(local('Use a trusted second computer for the displayed rclone authorize command. This assistant never opens a browser.','Führe den angezeigten rclone-authorize-Befehl auf einem zweiten vertrauenswürdigen Rechner aus. Dieser Assistent öffnet keinen Browser.'))
    write(local('Tokens and passwords are hidden. Ctrl+C cancels without replacing your saved configuration.','Tokens und Passwörter werden verdeckt eingegeben. Strg+C bricht ab, ohne deine gespeicherte Konfiguration zu ersetzen.'))
    state=None; answer=None
    for step in range(160):
        env={key:value for key,value in os.environ.items() if not key.startswith('RCLONE_')}
        # Documented rclone option-to-environment mapping. Never enable DEBUG:
        # rclone's debug output can include environment option values.
        command=[executable,'--config',str(config),'--cache-dir',str(cache),
                 '--log-level','ERROR','--contimeout','15s','--timeout','1m',
                 'config','update',remote,'config_is_local=false','--non-interactive','--all']
        if state is not None:
            command.append('--continue')
            env['RCLONE_STATE']=state
            env['RCLONE_RESULT']=answer or ''
        try:
            response=run(command,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL,timeout=180,check=False)
        except subprocess.TimeoutExpired as exc:
            raise OfflineError('The provider setup step timed out.','source_timeout') from exc
        if response.returncode or len(response.stdout)>MAX_RESPONSE:
            raise OfflineError('Provider setup failed; check the selected settings and connectivity.','setup_failed')
        try: question=json.loads(response.stdout)
        except (ValueError,UnicodeDecodeError) as exc:
            raise OfflineError('Unsupported rclone configuration response.','setup_protocol') from exc
        if not isinstance(question,dict) or not isinstance(question.get('State',''),str):
            raise OfflineError('Unsupported rclone configuration response.','setup_protocol')
        state=question.get('State','')
        if not state:
            if question.get('Error'): raise OfflineError('Provider setup did not complete.','setup_failed')
            # The assistant asks only allowlisted options; strip unused backend
            # defaults before the manager independently validates the result.
            parser=configparser.ConfigParser(interpolation=None); parser.read(config)
            if remote not in parser or parser[remote].get('type')!=spec['backend']:
                raise OfflineError('Provider setup returned an unexpected backend.','invalid_config')
            clean=configparser.ConfigParser(interpolation=None)
            clean[remote]={key:value for key,value in parser[remote].items() if key in spec['config_keys']}
            output=io.StringIO(); clean.write(output)
            Path(config).write_text(output.getvalue())
            write(local('Setup complete. Return to OfflineWerk and verify the first import.','Einrichtung abgeschlossen. Kehre zu OfflineWerk zurück und prüfe den Erstimport.'))
            return {'ok':True,'steps':step+1,'authorization':'manual-headless'}
        if len(state)>16384: raise OfflineError('Configuration state exceeds its limit.','setup_protocol')
        option=question.get('Option')
        if question.get('Error'):
            # Provider errors can contain submitted tokens. Do not echo them.
            write(local('The provider rejected the previous answer. Please try again.','Der Anbieter hat die vorige Antwort abgewiesen. Bitte erneut versuchen.'))
        if option is None:
            # Errors can return a state without its question. Request it again;
            # never treat a missing Option as a successful completed setup.
            answer=''; continue
        if not isinstance(option,dict) or not isinstance(option.get('Name'),str):
            raise OfflineError('Unsupported configuration question.','setup_protocol')
        name=option['Name']; default=_value(option.get('Default'))
        if name=='config_is_local': answer='false'; continue
        if name=='scope' and spec['backend']=='drive': answer='drive.readonly'; continue
        if name=='env_auth' and spec['backend']=='s3': answer='false'; continue
        if name=='config_fs_advanced': answer='true' if provider=='sftp' else 'false'; continue
        if name not in spec['config_keys'] and not name.startswith('config_'):
            answer=default; continue
        if name=='token': answer=default; continue
        help_text=option.get('Help','')
        if isinstance(help_text,str): write(_display(help_text[:16000]))
        examples=option.get('Examples') or []
        if isinstance(examples,list):
            for example in examples[:80]:
                if isinstance(example,dict): write(_display(_value(example.get('Value'))+' — '+str(example.get('Help',''))[:1000]))
        hidden=bool(option.get('IsPassword')) or name in {'config_token','client_secret','pass','secret_access_key','session_token','key_pem','key_file_pass','bearer_token'}
        label=_display(name+(' [hidden]' if hidden else (' ['+default[:160]+']' if default else ''))+': ')
        entered=(password if hidden else prompt)(label)
        if not isinstance(entered,str) or len(entered.encode())>60000:
            raise OfflineError('Configuration answer exceeds its limit.','invalid_config')
        answer=entered if entered else default
    raise OfflineError('The configuration wizard exceeded its step limit.','setup_protocol')


def main(argv=None):
    parser=argparse.ArgumentParser(description='OfflineWerk manual cloud authorization assistant')
    parser.add_argument('--config',required=True)
    parser.add_argument('--remote',required=True)
    parser.add_argument('--provider',required=True)
    parser.add_argument('--cache-dir',required=True)
    args=parser.parse_args(argv)
    try:
        from .memory_policy import harden_process, require_private_memory
        harden_process()
        require_private_memory()
        runtime=_runtime_root()
        config=Path(args.config)
        if not config.is_absolute() or not config.is_relative_to(runtime) or config.is_symlink() or not config.is_file():
            raise OfflineError('Setup requires the active private credential lease.','unsafe_path')
        current=config.parent
        while current!=runtime:
            if current.is_symlink() or current.stat().st_uid!=os.getuid() or current.stat().st_mode & 0o077:
                raise OfflineError('The credential lease directory is not private.','runtime_permissions')
            current=current.parent
        if config.stat().st_mode & 0o077 or config.stat().st_uid!=os.getuid():
            raise OfflineError('The credential lease is not private.','runtime_permissions')
        configure(config,args.remote,args.provider,args.cache_dir)
        receipt=config.parent/'setup-result.json'
        with receipt.open('x') as handle:
            json.dump({'complete':True,'remote':args.remote,'provider':args.provider},handle)
        return 0
    except (OfflineError,OSError,KeyboardInterrupt,EOFError) as exc:
        print('OfflineWerk: '+getattr(exc,'code','setup_cancelled'),file=sys.stderr)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
