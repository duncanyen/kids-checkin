import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('upload', Path(__file__).resolve().parents[1]/'scripts/upload-approved-rebased-second-snapshots.py')
U = importlib.util.module_from_spec(spec)
spec.loader.exec_module(U)


def archive_fixture(change=None, extra=None):
    contents = {name: b'{}\n' for name in U.NAMES if name != 'manifest.private.json'}
    manifest = {'planHash': U.PLAN, 'batchPlanHash': U.BATCH, 'preflightHash': U.PREFLIGHT,
                'expiresAt': '2026-12-03T14:36:08.247Z',
                'entries': [{'path': n, 'bytes': len(b), 'sha256': U.digest(b)} for n, b in sorted(contents.items())]}
    mb = json.dumps(manifest).encode()
    contents['manifest.private.json'] = mb
    if change:
        change(contents)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as tar:
        for name, data in contents.items():
            member = tarfile.TarInfo('./'+name)
            member.size = len(data)
            tar.addfile(member, io.BytesIO(data))
        if extra:
            tar.addfile(extra)
    data = stream.getvalue()
    return data, {'expected_sha': U.digest(data), 'expected_size': len(data), 'manifest_sha': U.digest(mb)}


class Verification(unittest.TestCase):
    def test_exact_eight_files(self):
        data, expected = archive_fixture()
        self.assertEqual(len(U.verify_archive(data, **expected)['entries']), 7)

    def test_changed_entry_fails_even_when_outer_digest_is_recomputed(self):
        data, expected = archive_fixture(lambda files: files.update({'summary.json': b'changed'}))
        with self.assertRaisesRegex(RuntimeError, 'ENTRY_HASH'):
            U.verify_archive(data, **expected)

    def test_missing_file_and_unsafe_symlink_extra_file_are_rejected(self):
        data, expected = archive_fixture(lambda files: files.pop('farm-005.full.private.json'))
        with self.assertRaisesRegex(RuntimeError, 'EXACT_EIGHT'):
            U.verify_archive(data, **expected)
        for name in ('../escape', 'extra.json', 'summary.json'):
            member = tarfile.TarInfo(name)
            member.type = tarfile.SYMTYPE
            member.linkname = '/tmp/escape'
            data, expected = archive_fixture(extra=member)
            with self.assertRaisesRegex(RuntimeError, 'UNSAFE'):
                U.verify_archive(data, **expected)

    def test_archive_or_manifest_digest_mismatch_rejected(self):
        data, expected = archive_fixture()
        for key in ('expected_sha', 'manifest_sha'):
            changed = {**expected, key: '0'*64}
            with self.assertRaisesRegex(RuntimeError, 'MISMATCH'):
                U.verify_archive(data, **changed)

    def test_only_one_create_and_generation_pinned_readback_then_duplicate_create_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = root/'package'
            package.mkdir()
            archive = package/'second-batch-snapshots.private.tar.gz'
            archive.write_bytes(b'fixture')
            proposal = {'expiresAt': '2026-12-03T14:36:08.247Z'}
            command = ['gcloud', 'storage', 'cp', str(archive), U.URI, '--if-generation-match=0', '--billing-project=homebasedb']
            calls = []

            def run(cmd, **kwargs):
                calls.append(cmd)
                if cmd[2] == 'objects':
                    class Result:
                        stdout = json.dumps({'bucket': U.BUCKET, 'name': U.NAME, 'size': U.SIZE, 'generation': '123456'})
                    return Result()
                if cmd[3].startswith('gs://'):
                    Path(cmd[4]).write_bytes(b'fixture')
                return None

            with patch.object(U, 'PACKAGE', package), patch.object(U, 'ARCHIVE', archive), \
                    patch.object(U, 'proposal_check', return_value=(proposal, command)), \
                    patch.object(U, 'verify_archive', return_value={'expiresAt': proposal['expiresAt']}) as verifier, \
                    patch.object(U.subprocess, 'run', side_effect=run), \
                    patch.object(U.Path, 'home', return_value=root), contextlib.redirect_stdout(io.StringIO()):
                result = U.main(['--execute-approved'])
                self.assertEqual(result['generation'], '123456')
                self.assertEqual(verifier.call_count, 2)
                self.assertEqual(sum(c == command for c in calls), 1)
                downloads = [c for c in calls if len(c) > 3 and c[2] == 'cp' and c[3].startswith('gs://')]
                self.assertEqual(downloads[0][3], U.URI+'#123456')
                with self.assertRaises(FileExistsError):
                    U.main(['--execute-approved'])
                self.assertEqual(sum(c == command for c in calls), 1)
                U.main(['--verify-only'])
                self.assertEqual(sum(c == command for c in calls), 1)
                self.assertEqual(json.loads((Path(result['proofDirectory'])/'verification.json').read_text())['verifiedFilesIncludingManifest'], 8)


if __name__ == '__main__':
    unittest.main()
