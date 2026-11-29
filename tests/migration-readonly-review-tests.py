import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('review', ROOT / 'scripts/review-weapon-migration-readonly.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
NODE = '/workspace/.kids-checkin-tools/node_modules/node/bin/node'
A = {'uid': 'test-profile', 'groupId': 'test-group', 'accountId': 'test-account'}


def fixture():
    return dict(zip(m.paths(A), [{'farm': {'coins': 10000, 'ironhammer': 3, 'equippedWeapon': 'ironhammer'}},
                               {'accountId': A['accountId']}, {'members': [A['accountId']]}, None, None, None]))


class Tests(unittest.TestCase):
    def test_scope_strict_and_group_isolation(self):
        self.assertEqual(m.actor(A), A)
        for bad in ({**A, 'admin': True}, {**A, 'uid': ''}, {**A, 'groupId': 'g/x'}, {'uid': 'admin'}):
            with self.assertRaises(ValueError): m.actor(bad)
        self.assertNotEqual(m.scope(A), m.scope({**A, 'groupId': 'other'}))
        self.assertEqual(len(m.paths(A)), 6)

    def test_scope_hash_exact_javascript(self):
        a = {'uid': '測試', 'groupId': '群組', 'accountId': '帳號'}
        js = "let c=require('crypto'),a=JSON.parse(process.argv[1]);console.log(c.createHash('sha256').update(JSON.stringify([a.uid,a.groupId,a.accountId])).digest('hex'))"
        actual = subprocess.check_output([NODE, '-e', js, json.dumps(a)], text=True).strip()
        self.assertEqual(m.scope(a), actual)

    def test_batch_fixed_time_identity_missing_and_projection(self):
        stamp = '2026-11-29T04:00:00.123456Z'; names = [m.BASE + p for p in m.paths(A)]
        rows = [{'found': {'name': names[0], 'fields': {'farm': {'mapValue': {'fields': {'ironhammer': {'integerValue': '3'}}}}}}, 'readTime': stamp}]
        rows += [{'missing': n, 'readTime': stamp} for n in names[1:]]
        docs, got = m.parse_batch(rows, names, stamp)
        self.assertEqual(got, stamp); self.assertEqual(docs[m.paths(A)[0]]['farm']['ironhammer'], 3)
        for bad in (rows[:-1], rows + [rows[0]], [{**rows[0], 'readTime': 'other'}] + rows[1:],
                    [{'missing': 'projects/other/doc', 'readTime': stamp}] + rows[1:]):
            with self.assertRaises(ValueError): m.parse_batch(bad, names, stamp)

    def test_read_transport_endpoint_and_scope_only(self):
        with patch.object(m.subprocess, 'run') as auth:
            auth.return_value.returncode = 0; auth.return_value.stdout = 'fake-token'
            cloud = m.Cloud(m.paths(A))
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, limit): return json.dumps([{'missing': m.BASE + m.paths(A)[0], 'readTime': 'stamp'}]).encode()
        class Opener:
            def open(self, req, timeout):
                self.req = req; return Response()
        opener = Opener(); cloud.opener = opener
        cloud.batch(m.paths(A)[:1], 'stamp')
        self.assertEqual(opener.req.full_url, m.ENDPOINT)
        body = json.loads(opener.req.data)
        self.assertEqual(set(body), {'documents', 'mask', 'readTime'})
        self.assertNotIn('writes', body)
        self.assertNotIn('farm', m.MASK)
        with self.assertRaises(ValueError): cloud.batch(['groups/foreign/users/foreign'])

    def test_pinned_inspector_makes_exact_three_and_valid_plan(self):
        r = m.analyze(A, fixture(), ROOT, NODE, 'test-migration-review-01')
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['inspection']['counts']['ironhammer'], 3)
        self.assertEqual(r['inspection']['equippedWeapon'], 'ironhammer')
        self.assertEqual(r['plan']['scopes'][0]['allocationCount'], 1)
        self.assertEqual(r['plan']['scopes'][0]['actor'], A)
        self.assertFalse('approval' in r)

    def test_all_invalid_source_and_resource_boundaries_fail(self):
        for patchfarm in ({'ironhammer': -1}, {'ironhammer': 1.5}, {'coins': -1}, {'refinementStones': -1},
                          {'equippedWeapon': 'foreign'}, {'equippedBow': 'paladinbow'}, {'ironhammer': 9007199254740993}):
            with self.subTest(patchfarm=patchfarm):
                docs = fixture(); docs[m.paths(A)[0]]['farm'].update(patchfarm)
                self.assertTrue(m.analyze(A, docs, ROOT, NODE, 'test-migration-review-01')['issues'])

    def test_foreign_profile_group_existing_v2_journal_or_battle_no_inspection(self):
        changes = [(1, {'accountId': 'foreign'}), (1, {'accountId': A['accountId'], 'role': 'removed'}),
                   (2, {'members': []}), (3, {'status': 'active'}), (4, {'status': 'staging'}),
                   (5, {'result': None}), (0, {'farm': {'weaponSchemaVersion': 2}}), (0, None)]
        for index, data in changes:
            docs = fixture(); docs[m.paths(A)[index]] = data
            with patch.object(m.subprocess, 'run', side_effect=AssertionError('must reject before node')):
                r = m.analyze(A, docs, ROOT, NODE, 'test-migration-review-01')
                self.assertTrue(r['issues']); self.assertIsNone(r['plan'])

    def test_source_pin_exact_git_and_b1_compatibility(self):
        import hashlib
        for name, expected in m.SOURCE.items():
            content = subprocess.check_output(['git', 'show', m.CANDIDATE + ':' + name], cwd=ROOT)
            self.assertEqual(hashlib.sha256(content).hexdigest(), expected)
            b1 = subprocess.check_output(['git', 'show', '363621ced38e9ca704b16ee61ff2213866766510:' + name], cwd=ROOT)
            self.assertEqual(content, b1)

    def test_unknown_write_or_apply_option_rejected_before_network(self):
        for option in ('--apply', '--migrate', '--force'):
            r = subprocess.run(['python3', str(ROOT / 'scripts/review-weapon-migration-readonly.py'), option], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)

    def test_node22_reused_without_installing(self):
        with patch.object(m.shutil, 'which', return_value=NODE):
            self.assertEqual(m.find_node22(), NODE)

    def test_private_outputs_immutable(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'file.json'; m.save(p, {'valid': True})
            with self.assertRaises(FileExistsError): m.save(p, {'valid': False})
            self.assertEqual(json.loads(p.read_text()), {'valid': True})


if __name__ == '__main__': unittest.main()
