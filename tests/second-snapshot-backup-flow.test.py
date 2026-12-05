import contextlib
import datetime
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('flow', Path(__file__).resolve().parents[1] / 'scripts/refresh-second-snapshots-and-backup.py')
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)


def proposal(root, expired=False):
    prepared, package = root / 'base-prepared', root / 'package'
    prepared.mkdir(exist_ok=True)
    package.mkdir(exist_ok=True)
    F.save(prepared, 'operation.private.json', {'planHash': 'a' * 64, 'batchPlanHash': 'b' * 64})
    data = b'private snapshot fixture'
    (package / 'second-batch-final-snapshots.private.tar.gz').write_bytes(data)
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=-60 if expired else 600)
    p = {'status': 'REFRESHED_SECOND_SNAPSHOT_UPLOAD_PROPOSAL_ONLY', 'planHash': 'a' * 64, 'batchPlanHash': 'b' * 64,
         'preflightHash': 'c' * 64, 'archiveSha256': F.hashlib.sha256(data).hexdigest(), 'manifestSha256': 'd' * 64,
         'archiveBytes': len(data), 'fileCountIncludingManifest': 11, 'expiresAt': expires.isoformat(),
         'cloudWrites': False, 'migrationAuthorized': False, 'migrationExecuted': False, 'featureActivation': False}
    p['proposedUri'] = F.PREFIX + '/'.join([p['planHash'], p['batchPlanHash'], p['preflightHash'], p['archiveSha256'] + '.tar.gz'])
    p['uploadProposalHash'] = F.fingerprint(p)
    F.save(package, 'upload-proposal.json', p)
    return prepared, package, p


class FlowTests(unittest.TestCase):
    def test_migration_actions_rejected_before_source_loading_or_subprocess(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(F.subprocess, 'run') as run:
            runner = F.Runner(Path(tmp))
            for action in ['migrate', 'resume', 'rollback', 'deploy']:
                with self.assertRaisesRegex(ValueError, 'FORBIDDEN'):
                    runner.node_operation(Path(tmp), action)
            run.assert_not_called()

    def test_upload_is_once_only_and_uses_constructed_generation_zero_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, package, p = proposal(root)
            runner = F.Runner(root)
            p['uploadCommandArguments'] = ['do-not-execute-this']
            with mock.patch.object(runner, 'validate_package', return_value=p), mock.patch.object(F.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0)) as run:
                runner.upload_once(prepared, package)
                args = run.call_args.args[0]
                self.assertEqual(args[:3], ['gcloud', 'storage', 'cp'])
                self.assertEqual(args[4], p['proposedUri'])
                self.assertIn('--if-generation-match=0', args)
                with self.assertRaises(FileExistsError):
                    runner.upload_once(prepared, package)
                self.assertEqual(run.call_count, 1)

    def test_expired_or_nearly_expired_package_never_reaches_upload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, package, p = proposal(root, expired=True)
            with mock.patch.object(F.Runner, 'validate_package', return_value=p), mock.patch.object(F.subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'SNAPSHOT_EXPIRED'):
                    F.Runner(root).upload_once(prepared, package)
                run.assert_not_called()
                self.assertFalse((root / 'upload-attempt.private.json').exists())

    def test_upload_failure_does_not_retry_and_preserves_attempt_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, package, p = proposal(root)
            with mock.patch.object(F.Runner, 'validate_package', return_value=p), mock.patch.object(F.subprocess, 'run', return_value=types.SimpleNamespace(returncode=1)) as run:
                with self.assertRaisesRegex(ValueError, 'VERIFY_ONLY_NO_RESUBMIT'):
                    F.Runner(root).upload_once(prepared, package)
                self.assertEqual(run.call_count, 1)
                self.assertTrue((root / 'upload-attempt.private.json').exists())

    def test_wrong_destination_or_modified_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            prepared, package, p = proposal(Path(tmp))
            self.assertEqual(F.validate_proposal(prepared, package), p)
            p['proposedUri'] = 'gs://other-bucket/private.tar.gz'
            p['uploadProposalHash'] = F.fingerprint({k: v for k, v in p.items() if k != 'uploadProposalHash'})
            (package / 'upload-proposal.json').write_text(json.dumps(p))
            with self.assertRaisesRegex(ValueError, 'DESTINATION_MISMATCH'):
                F.validate_proposal(prepared, package)

    def fake_runner(self, p, calls):
        class Fake:
            def __init__(self, work):
                self.work = work

            def validate_package(self, prepared, package):
                return p

            def upload_once(self, prepared, package):
                calls.append('upload')

            def prepare_toolkit(self, toolkit, parent, prepared):
                self.node_operation(toolkit, 'prepare', '--parent-prepared', parent, '--output', prepared)

            def node_operation(self, prepared, operation, *args):
                calls.append(operation)
                if operation not in F.READ_MODES:
                    raise AssertionError('write action in snapshot flow')
                options = dict(zip(map(str, args[::2]), map(str, args[1::2])))
                out = Path(options['--output']) if '--output' in options else prepared
                if operation != 'review':
                    out.mkdir(parents=True)
                if operation == 'verify-upload':
                    F.save(out, 'verification.json', {'status': 'REFRESHED_SECOND_SNAPSHOT_OFF_MACHINE_VERIFIED',
                           'archiveSha256': p['archiveSha256'], 'preflightHash': p['preflightHash'],
                           'uploadProposalHash': p['uploadProposalHash'], 'generation': '123', 'verifiedFilesIncludingManifest': 11})
                if operation == 'prepare':
                    F.save(out, 'design.private.json', {'plan': {'farms': [
                        {'expectedPaidWeapons': 3 if i == 0 else 0, 'expectedAllocationCount': 3 if i == 0 else 0}
                        for i in range(5)]}})
                if operation == 'bind':
                    binding = {'snapshotGeneration': '123', 'offMachineVerified': True}
                    F.save(out, 'entry-review.private.json', {'binding': binding, 'entryBindingHash': F.fingerprint(binding), 'blockers': []})
        return Fake

    def test_entire_workflow_renews_captures_uploads_verifies_and_reviews_without_migrating(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            _, _, p = proposal(root)
            calls = []
            work = root / 'flow'
            args = types.SimpleNamespace(verify_only=False, output=work, seed_prepared=root, source_commit='f' * 40)
            with mock.patch.object(F, 'verify_source', return_value={'parentPrepared': str(root / 'parent')}), mock.patch.object(F, 'download_toolkit', return_value=root / 'fixed-toolkit'), mock.patch.object(F, 'Runner', self.fake_runner(p, calls)):
                report = F.workflow(args)
            self.assertEqual(calls, ['prepare', 'capture', 'upload', 'verify-upload', 'bind', 'review'])
            self.assertEqual(report['status'], 'REFRESHED_SECOND_FINAL_READY_FOR_SEPARATE_APPROVAL')
            self.assertFalse(report['migrationAuthorized'])
            self.assertFalse(report['migrationExecuted'])
            self.assertEqual(report['expectedPaidWeapons'], 3)
            self.assertTrue((work / 'flow.private.json').exists())

    def test_verify_only_never_uploads_and_can_verify_expired_historical_archive(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            prepared, package, p = proposal(root, expired=True)
            F.save(root, 'flow.private.json', {'preparedDirectory': str(prepared), 'packageDirectory': str(package),
                                             'proposalHash': p['uploadProposalHash'], 'migrationAuthorized': False})
            calls = []
            args = types.SimpleNamespace(verify_only=True, output=root, seed_prepared=None)
            with mock.patch.object(F, 'Runner', self.fake_runner(p, calls)):
                report = F.workflow(args)
            self.assertEqual(calls, ['verify-upload'])
            self.assertEqual(report['status'], 'SNAPSHOT_OFF_MACHINE_VERIFIED_HISTORICAL_ONLY')
            self.assertFalse(report['cloudWrites'])
            self.assertFalse(report['finalApprovalEntryCreated'])

    def test_changed_flow_proposal_stops_verify_only_before_cloud_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prepared, package, p = proposal(root)
            F.save(root, 'flow.private.json', {'preparedDirectory': str(prepared), 'packageDirectory': str(package),
                                             'proposalHash': 'changed', 'migrationAuthorized': False})
            calls = []
            with mock.patch.object(F, 'Runner', self.fake_runner(p, calls)):
                with self.assertRaisesRegex(ValueError, 'ORIGINAL_FLOW_PROPOSAL_CHANGED'):
                    F.workflow(types.SimpleNamespace(verify_only=True, output=root))
            self.assertEqual(calls, [])

    def test_real_fourteen_file_seed_pins_match_and_changed_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = Path(__file__).resolve().parents[1]
            pins = json.loads((repo / 'scripts/refreshed-second-sources.json').read_text())['files']
            for name in pins:
                file = root / 'source' / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes((repo / name).read_bytes())
            F.save(root, 'operation.private.json', {'mode': 'REFRESHED_SECOND_WRITE_KIT', 'project': 'homebasedb',
                   'database': '(default)', 'planHash': F.SEED_PLAN, 'sourceSha256': pins})
            self.assertEqual(F.verify_source(root)['sourceSha256'], pins)
            with self.assertRaisesRegex(ValueError, 'EXACT_REVIEWED_SECOND_SOURCE_REQUIRED'):
                F.verify_source(root, seed=True)
            (root / 'source/scripts/refresh-second-batch-entry.cjs').write_text('modified')
            with self.assertRaisesRegex(ValueError, 'PINNED_ENTRY_SOURCE_CHANGED'):
                F.verify_source(root)

    def test_fixed_toolkit_download_is_pinned_and_not_copied_from_old_seed(self):
        repo = Path(__file__).resolve().parents[1]
        commit = 'f' * 40
        urls = []

        class Response:
            def __init__(self, data):
                self.data = data
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def read(self, limit):
                return self.data[:limit]

        class Opener:
            def open(self, url, **kwargs):
                urls.append(url)
                prefix = 'https://raw.githubusercontent.com/duncanyen/kids-checkin/' + commit + '/'
                self_case.assertTrue(url.startswith(prefix))
                return Response((repo / url[len(prefix):]).read_bytes())

        self_case = self
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(F.urllib.request, 'build_opener', return_value=Opener()):
            root = Path(tmp)
            toolkit = F.download_toolkit(root, commit)
            self.assertEqual(len(urls), 15)
            self.assertTrue((toolkit / 'scripts/refresh-second-batch-entry.cjs').is_file())
            self.assertEqual(F.fingerprint(F.read_json(toolkit / 'scripts/refreshed-second-sources.json')['files']), F.SOURCE_HASH)


if __name__ == '__main__':
    unittest.main()
