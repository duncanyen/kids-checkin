import copy
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('b3', ROOT / 'scripts/deploy-approved-b3-hosting.py')
b3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b3)
c = b3.core()


def prep(path):
    (path / 'site').mkdir()
    for name in b3.FILES:
        data = subprocess.check_output(['git', 'show', b3.CANDIDATE + ':game-admin/site/' + name], cwd=ROOT)
        (path / 'site' / name).write_bytes(data)
    (path / 'firebase.json').write_text(json.dumps({'hosting': b3.HOSTING}))
    (path / '.firebaserc').write_text(json.dumps(b3.RC))


class Tests(unittest.TestCase):
    def test_pinned_assets_and_semantic_config(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); prep(p); b3.validate(p)
            (p / 'firebase.json').write_text(json.dumps({'hosting': b3.HOSTING}, indent=4))
            b3.validate(p)

    def test_changed_missing_extra_and_symlink_rejected(self):
        for mode in ('changed', 'missing', 'extra', 'symlink'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                p = Path(d); prep(p)
                f = p / 'site' / 'app.js'
                if mode == 'changed': f.write_text('changed')
                if mode == 'missing': f.unlink()
                if mode == 'extra': (p / 'site' / 'secret.json').write_text('{}')
                if mode == 'symlink': f.unlink(); f.symlink_to(p / 'firebase.json')
                with self.assertRaises(ValueError): b3.validate(p)

    def test_other_target_or_functions_config_rejected(self):
        for mutate in ('target', 'functions', 'rewrite'):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d); prep(p)
                cfg = {'hosting': copy.deepcopy(b3.HOSTING)}
                if mutate == 'target': cfg['hosting']['target'] = 'another'
                if mutate == 'functions': cfg['functions'] = {'source': 'functions'}
                if mutate == 'rewrite': cfg['hosting']['rewrites'] = [{'source': '**', 'function': 'x'}]
                (p / 'firebase.json').write_text(json.dumps(cfg))
                with self.assertRaises(ValueError): b3.validate(p)

    def test_command_exactly_hosting_only(self):
        args = b3.deploy_args('node', 'cli', Path('/prep'))
        self.assertEqual(args, ['node', 'cli', 'deploy', '--project=homebasedb', '--config=/prep/firebase.json',
                                '--only=hosting:nexus-game-admin', '--non-interactive'])
        self.assertNotIn('--force', args)

    def test_attempt_marker_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); marker = p / 'marker'
            b3.reserve(c, p, {'id': 1}, marker)
            with self.assertRaises(FileExistsError): b3.reserve(c, p, {'id': 2}, marker)
            self.assertEqual(json.loads((p / 'attempt.json').read_text()), {'id': 1})

    def test_protects_b2_and_all_original_functions(self):
        rows = {}
        for name in c.DOCUMENTS:
            key = 'projects/homebasedb/locations/asia-east1/functions/' + name
            rows[key] = {'name': key, 'state': 'ACTIVE', 'serviceConfig': {'environmentVariables': c.PARAMS}}
        rows['old'] = {'name': 'old', 'revision': 'one'}
        class Cloud:
            def functions(self): return rows
            def request(self, url, body=None): return {}
        with patch.object(c, 'run_policy', return_value={}):
            a = b3.protected(c, Cloud())
            self.assertEqual(len(a['functions']), 9)
            rows['old']['revision'] = 'two'
            self.assertNotEqual(a, b3.protected(c, Cloud()))
            next(iter(rows.values()))['serviceConfig'] = {'environmentVariables': {**c.PARAMS, 'NEXUS_REFINEMENT_STATISTICS_ENABLED': 'true'}}
            with self.assertRaises(ValueError): b3.protected(c, Cloud())

    def test_api_file_pagination_hash_and_extras(self):
        class Cloud:
            def __init__(self): self.calls = 0
            def request(self, url):
                self.calls += 1
                if self.calls == 1: return {'files': [{'path': '/a', 'hash': 'a'}], 'nextPageToken': 'next'}
                return {'files': [{'path': '/b', 'hash': 'b'}, {'path': '/__/firebase/init.js', 'hash': 'init'}]}
        b3.verify_version_files(Cloud(), 'sites/homebasedb/versions/new', {'/a': 'a', '/b': 'b'})
        with self.assertRaises(ValueError): b3.verify_version_files(Cloud(), 'sites/homebasedb/versions/new', {'/a': 'wrong', '/b': 'b'})
        with self.assertRaises(ValueError): b3.verify_version_files(Cloud(), 'sites/homebasedb/versions/new', {'/a': 'a'})

    def test_postcheck_success_and_drift_never_deploys(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); app = p / 'prep'; app.mkdir(); prep(app)
            evidence = p / 'evidence'; evidence.mkdir()
            c.save(evidence / 'attempt.json', {'candidate': b3.CANDIDATE, 'prep': str(app), 'startedAt': '2026-11-29T03:00:00+00:00', 'gzipHashes': {}})
            c.save(evidence / 'baseline.json', {'same': True})
            release = {'name': 'release', 'version': {'name': 'sites/homebasedb/versions/new'}, 'releaseTime': '2026-11-29T03:01:00Z'}
            version = {'config': {'headers': [{'glob': h['source'], 'headers': {x['key']: x['value'] for x in h['headers']}} for h in b3.HOSTING['headers']]}}
            with patch.object(b3, 'live', return_value=release), patch.object(b3, 'finalized', return_value=version), \
                 patch.object(b3, 'verify_version_files'), patch.object(b3, 'verify_public'), \
                 patch.object(b3, 'protected', return_value={'same': True}) as protect, \
                 patch.object(subprocess, 'Popen', side_effect=AssertionError('postcheck must not deploy')), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(b3.postcheck(c, None, evidence, app))
                protect.return_value = {'same': False}
                self.assertFalse(b3.postcheck(c, None, evidence, app))
                report = json.loads((evidence / 'postcheck.json').read_text())
                self.assertEqual(report['status'], 'POSTCHECK_REQUIRED_NO_RESUBMIT')
                self.assertEqual(report['manualBrowserAcceptance'], 'PENDING')

    def test_fixed_core_hash(self):
        self.assertEqual(hashlib.sha256((ROOT / 'scripts/deploy-approved-b2-closed.py').read_bytes()).hexdigest(), b3.CORE_SHA)

    def test_node_gzip_matches_cli_stream(self):
        node = '/workspace/.kids-checkin-tools/node_modules/node/bin/node'
        if not Path(node).exists(): self.skipTest('Node22 path absent')
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); prep(p)
            hashes = b3.gzip_hashes(node, p)
            js = "const fs=require('fs'),z=require('zlib'),c=require('crypto'),h=c.createHash('sha256');fs.createReadStream(process.argv[1]).pipe(z.createGzip({level:9})).pipe(h);h.on('finish',()=>console.log(h.digest('hex')))"
            actual = subprocess.check_output([node, '-e', js, str(p / 'site/app.js')], text=True).strip()
            self.assertEqual(hashes['/app.js'], actual)
            self.assertNotEqual(actual, b3.FILES['app.js'])


if __name__ == '__main__': unittest.main()
