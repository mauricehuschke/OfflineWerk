"""Documentation regressions: detect stale translations and broken navigation."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('documentation_checks', ROOT / 'scripts/check-docs.py')
docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(docs)


class DocumentationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pair('README.md', 'Overview', 'Überblick')
        self.pair('docs/INSTALL.md', 'Installation', 'Installation')

    def pair(self, name, english_heading, german_heading):
        english = self.root / name
        english.parent.mkdir(parents=True, exist_ok=True)
        german = docs.german_path(english)
        english.write_text(f'# {english_heading}\n\nEnglish | [Deutsch]({german.name})\n\n## First steps\n\nUse the actual commands.\n')
        german.write_text(f'# {german_heading}\n\n[English]({english.name}) | Deutsch\n\n## Erste Schritte\n\nVerwende die tatsächlichen Befehle.\n')

    def test_project_pairs_links_and_reviewed_versions_are_current(self):
        self.assertEqual(docs.check(ROOT), [])

    def test_changed_translation_is_detected_until_the_pair_is_reviewed(self):
        docs.record(self.root)
        self.assertEqual(docs.check(self.root), [])
        german = self.root / 'README.de.md'
        german.write_text(german.read_text() + '\nEine geänderte Voraussetzung.\n')
        self.assertTrue(any('changed since' in item for item in docs.check(self.root)))
        docs.record(self.root, ['README.md'])
        self.assertEqual(docs.check(self.root), [])

    def test_missing_counterpart_is_not_silently_removed_from_inventory(self):
        docs.record(self.root)
        (self.root / 'README.de.md').unlink()
        errors = docs.check(self.root)
        self.assertTrue(any('missing language counterpart' in item for item in errors))
        with self.assertRaises(ValueError):
            docs.record(self.root)

    def test_links_stay_in_language_and_translated_heading_links_resolve(self):
        english = self.root / 'README.md'
        german = self.root / 'README.de.md'
        english.write_text(english.read_text() + '\n[Install](docs/INSTALL.md#first-steps)\n')
        german.write_text(german.read_text() + '\n[Installieren](docs/INSTALL.de.md#erste-schritte)\n')
        # A fenced example is not an actual navigation link.
        german.write_text(german.read_text() + '\n```markdown\n[Example](absent.md#example)\n```\n')
        german.write_text(german.read_text() + '\nLiteral `lookup["x"]["y"]` is code.\n- `field`\n')
        self.assertEqual(docs.structure_errors(self.root), [])
        german.write_text(german.read_text() + '\n[Falsch](docs/INSTALL.md#absent)\n')
        errors = docs.structure_errors(self.root)
        self.assertTrue(any('changes language' in item for item in errors))
        self.assertTrue(any('heading does not exist' in item for item in errors))
        with self.assertRaises(ValueError):
            docs.record(self.root)

    def test_examples_are_not_switches_and_unsupported_links_are_rejected(self):
        english = self.root / 'README.md'
        original = english.read_text()
        english.write_text('# Overview\n\n```text\nEnglish | [Deutsch](README.de.md)\n```\n')
        self.assertTrue(any('missing language switch' in item for item in docs.structure_errors(self.root)))
        examples = [
            ('[Another German link](README.de.md)', 'changes language'),
            ('[Missing][ref]\n\n[ref]: absent.md', 'reference-style'),
            ('<a href="absent.md">Missing</a>', 'HTML links'),
            ('Heading\n=======', 'Setext headings'),
        ]
        for extra, error in examples:
            with self.subTest(extra=extra):
                english.write_text(original + '\n' + extra + '\n')
                self.assertTrue(any(error in item for item in docs.structure_errors(self.root)))
                with self.assertRaises(ValueError):
                    docs.record(self.root)

    def test_invalid_manifest_is_reported_without_an_uncaught_exception(self):
        path = self.root / docs.MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('[]\n')
        self.assertTrue(any('unsupported manifest format' in item for item in docs.check(self.root)))
        with self.assertRaises(ValueError):
            docs.record(self.root, ['README.md'])

    def test_recording_one_review_does_not_hide_another_stale_pair(self):
        docs.record(self.root)
        for name in ('README.md', 'docs/INSTALL.md'):
            path = self.root / name
            path.write_text(path.read_text() + '\nAdditional requirement.\n')
        docs.record(self.root, ['README.md'])
        errors = docs.check(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn('docs/INSTALL.md: pair changed', errors[0])
        state = json.loads((self.root / docs.MANIFEST).read_text())
        self.assertEqual(len(state['pairs']), 2)


if __name__ == '__main__':
    unittest.main()
