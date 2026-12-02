"""Persistent GitHub release discovery; no unattended privileged code install.

Policy and download state belong to the registered data disk. A fixed source
locator points to a cumulative signed catalog; selected payloads keep its full
signature envelope. Network loss leaves installed data usable and schedules a
bounded retry. The timer never retries a privileged or destructive action.
"""
from __future__ import annotations

import copy
import hashlib
import time

from .components import (CODE_TYPES, DIGEST, REPOSITORY,
                         _accept_sequence, canonical, decode, fail, load_trust,
                         read_regular, verify_envelope)
from .errors import OfflineError

MODES = ('manual', 'check', 'download', 'auto-content')
CHANNELS = ('stable', 'preview')


class UpdateChannel:
    def __init__(self, updater, *, clock=time.time):
        self.updater = updater
        self.storage = updater.storage
        self.clock = clock

    def policy(self):
        self.storage.validate()
        path = self.storage.safe_path('system/updates/policy.json')
        value = decode(read_regular(path)) if path.exists() else {
            'schema_version': 1, 'channel': 'stable', 'mode': 'check', 'interval_hours': 24}
        self._validate_policy(value)
        return value

    @staticmethod
    def _validate_policy(value):
        if (not isinstance(value, dict)
                or set(value) != {'schema_version', 'channel', 'mode', 'interval_hours'}
                or type(value['schema_version']) is not int or value['schema_version'] != 1
                or value['channel'] not in CHANNELS or value['mode'] not in MODES
                or type(value['interval_hours']) is not int or not 1 <= value['interval_hours'] <= 168):
            fail('Invalid update policy.', 'invalid_request')

    def configure(self, value):
        value = {'schema_version': 1, **value}
        self._validate_policy(value)
        with self.storage.lock():
            old = self.policy()
            self.storage.atomic_json(self.storage.safe_path('system/updates/policy.json'), value)
            state = self._state()
            if value['channel'] != old['channel']:
                state = {'schema_version': 1, 'phase': 'not_checked'}
            # A changed policy takes effect at the next idle scheduler pass.
            state['next_check_at'] = 0
            self._save(state)
        return {'ok': True, 'policy': value, 'catalog_url': self.url(value)}

    def url(self, policy=None):
        policy = policy or self.policy()
        if self.updater.arch not in ('amd64', 'arm64'):
            fail('No release channel exists for this processor.', 'component_incompatible')
        return f"https://github.com/{REPOSITORY}/releases/download/updates-{policy['channel']}/catalog-{self.updater.arch}.json"

    def _state(self):
        self.storage.validate()
        path = self.storage.safe_path('system/updates/channel-state.json')
        value = decode(read_regular(path)) if path.exists() else {'schema_version': 1, 'phase': 'not_checked'}
        if not isinstance(value, dict) or type(value.get('schema_version')) is not int or value.get('schema_version') != 1:
            fail('Update channel state is damaged.', 'state_corrupt')
        for field in ('next_check_at', 'last_check_at', 'last_attempt_at', 'last_download_at', 'last_install_at', 'consecutive_failures'):
            if field in value and (type(value[field]) is not int or not 0 <= value[field] <= 2**53-1):
                fail('The saved update schedule is invalid.', 'state_corrupt')
        for field in ('available', 'blocked'):
            if field in value and (not isinstance(value[field], list) or len(value[field]) > 256 or any(not isinstance(item, dict) for item in value[field])):
                fail('The saved update inventory is invalid.', 'state_corrupt')
        return value

    def _save(self, state):
        self.storage.atomic_json(self.storage.safe_path('system/updates/channel-state.json'), state)

    def status(self):
        policy = self.policy()
        state = self._state()
        if state.get('phase') == 'restart_required' and not self.updater.status()['restart_required']:
            state = copy.deepcopy(state)
            state['phase'] = 'current'
        return {'policy': policy, 'catalog_url': self.url(policy), 'state': state,
                'automatic_code_install': False, 'publisher_trust_required': True}

    def _pending(self):
        path = self.storage.safe_path('system/updates/transaction.json')
        pending = decode(read_regular(path)) if path.exists() else None
        return pending if pending and pending.get('stage') not in ('completed', 'cancelled') else None

    def _cached(self):
        state = self._state()
        digest = state.get('catalog_sha256')
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            fail('Check for an approved release first.', 'update_not_checked')
        envelope = decode(read_regular(self.storage.safe_path('system/updates/channel-catalog.json')))
        signed = verify_envelope(envelope, load_trust(self.updater.trust_store, owner=self.updater.trust_owner), now=self.updater.now)
        if hashlib.sha256(canonical(signed)).hexdigest() != digest:
            fail('The cached catalog changed.', 'update_changed')
        if signed['channel'] != self.policy()['channel']:
            fail('The cached catalog belongs to a different channel.', 'update_changed')
        return envelope

    def _failed(self, error):
        with self.storage.lock():
            state = self._state()
            attempts = state.get('consecutive_failures', 0)
            attempts = attempts + 1 if type(attempts) is int and 0 <= attempts < 16 else 1
            # Five minutes, ten minutes, ... no more than six hours. Manual
            # checks can retry immediately and installed content is untouched.
            delay = min(21600, 300 * 2 ** min(attempts - 1, 7))
            state.update(last_error=getattr(error, 'code', 'io_error'),
                         last_attempt_at=int(self.clock()), consecutive_failures=attempts,
                         next_check_at=int(self.clock()) + delay, phase='waiting')
            self._save(state)

    def check(self):
        policy = self.policy()
        if self._pending():
            fail('Recover the unfinished update before checking a new release.', 'update_pending')
        try:
            envelope = self.updater.download_catalog(self.url(policy))
            plan = self.updater.plan_catalog(envelope)
            if envelope['signed']['channel'] != policy['channel']:
                fail('The release catalog has the wrong channel.', 'component_incompatible')
            with self.storage.lock():
                if self.policy() != policy or self._pending():
                    fail('Update settings or the active transaction changed.', 'update_changed')
                # Receiving verified metadata advances replay/withdrawal state,
                # even if no payload needs downloading or a version is blocked.
                current = self.updater._local_state()
                _accept_sequence(envelope['signed'], current)
                self.storage.atomic_json(self.storage.safe_path('system/updates/components.json'), current)
                self.storage.atomic_json(self.storage.safe_path('system/updates/channel-catalog.json'), envelope)
                state = {'schema_version': 1, 'phase': 'available' if plan['components'] else 'current',
                         'catalog_sha256': plan['catalog_sha256'], 'channel': policy['channel'],
                         'sequence': plan['sequence'], 'last_check_at': int(self.clock()),
                         'next_check_at': int(self.clock()) + policy['interval_hours'] * 3600,
                         'consecutive_failures': 0, 'last_error': None,
                         'available': plan['components'], 'blocked': plan['blocked'],
                         'download_bytes': plan['download_bytes']}
                self._save(state)
            return {**plan, 'state': state, 'catalog_url': self.url(policy)}
        except (OfflineError, OSError) as exc:
            try:
                self._failed(exc)
            except (OfflineError, OSError):
                pass  # A disconnected data disk must never redirect state to SSD.
            raise

    def download(self, *, content_only=False):
        envelope = self._cached()
        plan = self.updater.plan_catalog(envelope, content_only=content_only)
        selected = [item['id'] for item in plan['components']]
        if not selected:
            return {**plan, 'selection': [], 'state': 'current'}
        destination = self.storage.safe_path('staging/components/download-' + plan['catalog_sha256'])
        try:
            with self.storage.lock():
                state = self._state()
                state.update(phase='downloading', downloading=selected)
                self._save(state)
            result = self.updater.download_component(envelope, destination, selected=selected)
            self.updater.inspect_bundle(destination, selected=selected)
            with self.storage.lock():
                state = self._state()
                if state.get('catalog_sha256') != plan['catalog_sha256']:
                    fail('The catalog changed during the download.', 'update_changed')
                state.update(phase='ready', downloaded=selected, last_download_at=int(self.clock()), last_error=None)
                state.pop('downloading', None)
                self._save(state)
            return {**plan, **result}
        except (OfflineError, OSError) as exc:
            try:
                self._failed(exc)
            except (OfflineError, OSError):
                pass
            raise

    def install(self, *, content_only=False, before_code=None):
        if self._pending():
            fail('Recover the unfinished update before installing another.', 'update_pending')
        result = self.download(content_only=content_only)
        if not result['selection']:
            return result
        if not content_only and any(item['type'] in CODE_TYPES for item in result['components']):
            if before_code is not None:
                before_code()
        applied = self.updater.apply_bundle(result['bundle'], selected=result['selection'], authorize_code=not content_only)
        with self.storage.lock():
            state = self._state()
            # Do not import/query new package code in the old interpreter after
            # replacing the core or an engine. The UI restarts this process.
            plan = {'components': [], 'blocked': []} if applied.get('restart_required') else self.updater.plan_catalog(self._cached())
            state.update(phase='restart_required' if applied.get('restart_required') else 'available' if plan['components'] else 'current',
                         available=plan['components'], blocked=plan['blocked'], last_install_at=int(self.clock()),
                         last_install=applied, last_error=None)
            self._save(state)
        return applied

    def reconcile(self):
        policy = self.policy()
        if policy['mode'] == 'manual':
            return {'ok': True, 'waiting': 'manual'}
        pending = self._pending()
        if pending:
            return {'ok': True, 'waiting': 'update_pending', 'transaction': pending['id']}
        state = self._state()
        due = state.get('next_check_at', 0)
        if type(due) not in (int, float):
            fail('The saved update schedule is invalid.', 'state_corrupt')
        if self.clock() < due:
            return {'ok': True, 'waiting': 'not_due', 'next_check_at': due}
        result = self.check()
        if policy['mode'] == 'download':
            result = self.download()
        elif policy['mode'] == 'auto-content':
            result = self.install(content_only=True)
        return result
