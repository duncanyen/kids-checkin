"""Offline verification of the production release boundaries; no cloud credentials."""
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


M = module('kingbow_release', ROOT / 'scripts/release-kingbow.py')
W = module('release_metadata', ROOT / 'scripts/release-weekly-rankings-20261130.py')
M.SPEC = json.loads((ROOT / 'scripts/kingbow-release-spec.json').read_text())
M.PLAYER_FILES = M.SPEC['playerFiles']


def source_path(path):
    return 'js/farm/' + path[5:] if path.startswith('game/') else 'game-admin/functions/' + path


def archive(commit, name):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for path in M.SPEC['targetFiles'][name]:
            content = subprocess.check_output(
                ['git', 'show', commit + ':' + source_path(path)], cwd=ROOT)
            z.writestr(path, content)
        z.writestr('unrelated-live-setting.cjs', b'const preserve = true;\n')
    return stream.getvalue()


class ReleaseTests(unittest.TestCase):
    def test_exact_target_patches_and_no_unrelated_source_changes(self):
        for name in M.SPEC['targetFiles']:
            original = archive(M.SPEC['patchBaseCommit'], name)
            changed, hashes = M.patch_archive(original, M.SPEC['patches'], W, name)
            with zipfile.ZipFile(io.BytesIO(changed)) as z:
                self.assertEqual(z.read('unrelated-live-setting.cjs'), b'const preserve = true;\n')
                for path in M.SPEC['targetFiles'][name]:
                    approved = subprocess.check_output(
                        ['git', 'show', M.COMMIT + ':' + source_path(path)], cwd=ROOT)
                    self.assertEqual(z.read(path), approved, (name, path))
            with self.assertRaisesRegex(M.Stop, 'UNREVIEWED_SOURCE_CONTEXT'):
                M.patch_archive(changed, M.SPEC['patches'], W, name)
            self.assertEqual(len(hashes), len(M.SPEC['targetFiles'][name]) + 1)

    def test_older_reward_sources_are_preserved(self):
        old = '19002b89d2a5bfe6874ffc8b3a95f62253a9b837'
        for name in ['gameOpsRedeem', 'gameOpsDailyChallenges']:
            original = archive(old, name)
            changed, _ = M.patch_archive(original, M.SPEC['patches'], W, name)
            with zipfile.ZipFile(io.BytesIO(changed)) as z:
                self.assertIn(b'kingbow', z.read('game/inventory-core.js'))
                self.assertEqual(z.read('unrelated-live-setting.cjs'), b'const preserve = true;\n')

    def test_missing_or_changed_source_stops(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, 'w') as z:
            z.writestr('domain.cjs', 'unexpected source')
        with self.assertRaisesRegex(M.Stop, 'SOURCE_MODULE_MISSING'):
            M.patch_archive(stream.getvalue(), M.SPEC['patches'], W, 'gameOpsAdmin')

    def test_spec_and_all_player_hashes_are_pinned(self):
        data = (ROOT / 'scripts/kingbow-release-spec.json').read_bytes()
        self.assertEqual(M.sha(data), M.SPEC_SHA)
        self.assertEqual(len(M.TARGETS), 8)
        self.assertEqual(len(M.PLAYER_FILES), 15)
        for path, expected in M.PLAYER_FILES.items():
            self.assertEqual(M.sha((ROOT / path).read_bytes()), expected, path)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / 'kingbow-release-spec.json').write_bytes(data)
            M.read_spec(out)
            (out / 'kingbow-release-spec.json').write_bytes(data + b' ')
            with self.assertRaisesRegex(M.Stop, 'SPEC_CHANGED'):
                M.read_spec(out)

    def test_existing_stat_override_must_match_and_reads_are_get_only(self):
        class FakeCloud:
            token = 'test-only'
            calls = []
            def refresh(self):
                pass
            @property
            def opener(self):
                return self
            def open(self, req, timeout):
                self.calls.append((req.get_method(), req.full_url))
                stats = {key: {'integerValue': str(value)} for key, value in
                         {'attack': 500, 'criticalRate': 5, 'chainCriticalRate': 10}.items()}
                if self.invalid:
                    stats['attack'] = {'integerValue': '9999'}
                doc = {'fields': {'weapons': {'mapValue': {'fields': {
                    'kingbow': {'mapValue': {'fields': stats}}
                }}}}}
                return io.BytesIO(json.dumps(doc if req.full_url.endswith('/combat') else {}).encode())
        cloud = FakeCloud()
        with patch.object(M, 'project_policy', return_value='unchanged'):
            cloud.invalid = False
            M.controls(cloud, W)
            self.assertEqual(len(cloud.calls), 5)
            self.assertTrue(all(method == 'GET' for method, _ in cloud.calls))
            cloud.invalid = True
            with self.assertRaisesRegex(M.Stop, 'OVERRIDE_DIFFERS'):
                M.controls(cloud, W)


if __name__ == '__main__':
    unittest.main()
