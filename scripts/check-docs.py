#!/usr/bin/env python3
"""Check paired English/German guides using inline links and ATX headings.

Hashes record the last manually reviewed pair. They detect changes since that
review; they cannot establish semantic equivalence or translate either file.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path('docs/translation-status.json')
LINK = re.compile(r'!?\[[^\]\n]*\]\(\s*(?:<([^>]+)>|([^\s)]+))(?:\s+"[^"]*")?\s*\)')


def documentation_files(root):
    paths = set(root.glob('*.md'))
    for directory in ('docs', 'catalogs'):
        paths.update((root / directory).rglob('*.md'))
    return sorted(path for path in paths if path.is_file() and not path.is_symlink())


def german_path(english):
    return english.with_name(english.stem + '.de.md')


def prose(text):
    """Exclude fenced examples from headings and link checks."""
    lines, fence = [], None
    for line in text.splitlines():
        match = re.match(r'^\s{0,3}(`{3,}|~{3,})', line)
        if match:
            mark = match.group(1)
            if fence is None:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence):
                fence = None
            continue
        if fence is None:
            lines.append(line)
    return '\n'.join(lines)


def heading_ids(text):
    text = prose(text)
    anchors, seen = set(), {}
    for match in re.finditer(r'^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$', text, re.MULTILINE):
        title = re.sub(r'<[^>]+>', '', match.group(1))
        title = re.sub(r'\[([^]]+)\]\([^)]*\)', r'\1', title)
        base = re.sub(r'[^\w -]', '', html.unescape(title).lower()).replace(' ', '-')
        candidate = base
        number = seen.get(base, 0)
        while candidate in anchors:
            number += 1
            candidate = base + '-' + str(number)
        seen[base] = number
        anchors.add(candidate)
    anchors.update(re.findall(r'<(?:a|h[1-6])\b[^>]*\b(?:id|name)=["\']([^"\']+)["\']', text))
    return anchors


def structure_errors(root):
    errors = []
    paths = documentation_files(root)
    for path in paths:
        relative = path.relative_to(root).as_posix()
        german = path.name.endswith('.de.md')
        counterpart = path.with_name(path.name[:-6] + '.md') if german else german_path(path)
        if not counterpart.is_file():
            errors.append(f'{relative}: missing language counterpart {counterpart.name}')
        text = path.read_text(encoding='utf-8')
        # Inline code is literal text, including examples such as a["x"]["y"].
        # Keep newlines so title/selector positioning remains meaningful.
        body = re.sub(r'(`+).*?\1', lambda match: re.sub(r'[^\n]', ' ', match.group(0)),
                      prose(text), flags=re.DOTALL)
        language_link = (f'[English]({counterpart.name}) | Deutsch' if german
                         else f'English | [Deutsch]({counterpart.name})')
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        switch = re.search('^' + re.escape(language_link) + '$', body, re.MULTILINE)
        if len(lines) < 2 or not lines[0].startswith('# ') or lines[1] != language_link:
            errors.append(f'{relative}: missing language switch immediately after the title: {language_link}')
            switch = None
        # Fail explicitly instead of silently overlooking unsupported syntax.
        if re.search(r'^ {0,3}\[[^\]\n]+\]:|\[[^\]\n]+\]\[[^\]\n]*\]', body, re.MULTILINE):
            errors.append(f'{relative}: reference-style links are not supported; use inline Markdown links')
        if re.search(r'<[^>]+\b(?:href|src)\s*=', body, re.IGNORECASE):
            errors.append(f'{relative}: HTML links are not supported; use inline Markdown links')
        if re.search(r'^(?!\s*#)\S[^\n]*\n {0,3}(?:=+|-+)\s*$', prose(text), re.MULTILINE):
            errors.append(f'{relative}: Setext headings are not supported; use # headings')
        for match in LINK.finditer(body):
            address = html.unescape(match.group(1) or match.group(2))
            url = urlsplit(address)
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path.resolve()
            if not target.is_relative_to(root.resolve()) or not target.exists():
                errors.append(f'{relative}: local link does not exist: {address}')
                continue
            if target.suffix == '.md' and target.is_file():
                is_switch = (target == counterpart.resolve() and switch is not None
                             and switch.start() <= match.start() < switch.end())
                if not is_switch and target.name.endswith('.de.md') != german:
                    errors.append(f'{relative}: document link changes language: {address}')
                if url.fragment and unquote(url.fragment) not in heading_ids(target.read_text(encoding='utf-8')):
                    errors.append(f'{relative}: heading does not exist: {address}')
    return errors


def pair_records(root):
    records = []
    for english in documentation_files(root):
        if english.name.endswith('.de.md'):
            continue
        german = german_path(english)
        if not german.is_file():
            continue
        records.append({
            'english': english.relative_to(root).as_posix(),
            'german': german.relative_to(root).as_posix(),
            'english_sha256': hashlib.sha256(english.read_bytes()).hexdigest(),
            'german_sha256': hashlib.sha256(german.read_bytes()).hexdigest(),
        })
    return records


def check(root):
    errors = structure_errors(root)
    path = root / MANIFEST
    try:
        recorded = json.loads(path.read_text(encoding='utf-8'))
        if (not isinstance(recorded, dict) or recorded.get('schema_version') != 1 or recorded.get('default_language') != 'en'
                or recorded.get('secondary_language') != 'de' or not isinstance(recorded.get('pairs'), list)):
            raise ValueError('unsupported manifest format')
        pairs = recorded['pairs']
        if any(not isinstance(item, dict) or not isinstance(item.get('english'), str) for item in pairs):
            raise ValueError('invalid pair record')
        previous = {item['english']: item for item in pairs}
        if len(previous) != len(pairs):
            raise ValueError('duplicate pair record')
    except (OSError, ValueError, TypeError) as exc:
        return errors + [f'{MANIFEST}: {exc}']
    current = {item['english']: item for item in pair_records(root)}
    for name in sorted(current.keys() | previous.keys()):
        if current.get(name) != previous.get(name):
            errors.append(f'{name}: pair changed since the recorded review; update/review both languages, then run scripts/check-docs.py --record {name}')
    return errors


def record(root, names=None):
    errors = structure_errors(root)
    if errors:
        raise ValueError('\n'.join(errors))
    current = {item['english']: item for item in pair_records(root)}
    path = root / MANIFEST
    if names is None:
        previous = current
    else:
        recorded = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        if not isinstance(recorded, dict) or not isinstance(recorded.get('pairs', []), list):
            raise ValueError('unsupported manifest format')
        previous = {item['english']: item for item in recorded.get('pairs', [])}
        for name in names:
            if name not in current:
                raise ValueError('Use the repository-relative English document path: ' + name)
            previous[name] = current[name]
        # Removed document pairs should not leave stale inventory entries.
        previous = {name: item for name, item in previous.items() if name in current}
    result = {'schema_version': 1, 'default_language': 'en', 'secondary_language': 'de',
              'meaning': 'Hashes of manually reviewed translation pairs; no automatic semantic verification.',
              'pairs': [previous[name] for name in sorted(previous)]}
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix('.json.part')
    pending.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    pending.replace(path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--check', action='store_true', help='Check pairs, review hashes and local links (default).')
    actions.add_argument('--record', action='append', metavar='ENGLISH_PATH', help='Record one manually reviewed pair; repeat for several pairs.')
    actions.add_argument('--record-all', action='store_true', help='Record all pairs after reviewing every translation.')
    args = parser.parse_args(argv)
    try:
        if args.record or args.record_all:
            record(ROOT, None if args.record_all else args.record)
        errors = check(ROOT)
        if errors:
            print('\n'.join(errors), file=sys.stderr)
            return 1
        print(f'Documentation OK: {len(pair_records(ROOT))} English/German pairs, review hashes and local links checked.')
        return 0
    except (OSError, ValueError, TypeError) as exc:
        print(f'Documentation check failed: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
