import copy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('resolver', ROOT / 'scripts/resolve-migration-profile-readonly.py')
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
m = r.load_review(ROOT / 'scripts/review-weapon-migration-readonly.py')
A = {'uid': 'admin-auth-uid', 'groupId': 'test-group', 'accountId': 'test-account'}


def snapshot():
    return {'actor': A, 'documents': {'users/' + A['uid']: None, 'groups/' + A['groupId']: {'members': [A['accountId']]},
            'groups/' + A['groupId'] + '/users/' + A['accountId']: {'farm': {'coins': 100}}}}


def doc(uid='player-profile', account='test-account', role='member'):
    return {'document': {'name': r.BASE + 'users/' + uid, 'fields': {'accountId': {'stringValue': account}, 'role': {'stringValue': role}}}}


class Tests(unittest.TestCase):
    def test_absent_wrong_and_missing_account_diagnosed_without_mutation(self):
        for value in (None, {}, {'role': 'admin'}, {'accountId': 'different'}):
            s = snapshot(); s['documents']['users/' + A['uid']] = value; before = copy.deepcopy(s)
            a, info = r.diagnose(m, s)
            self.assertEqual(a, A); self.assertFalse(info['oldProfileAccountMatches']); self.assertEqual(s, before)

    def test_removed_original_profile_not_reassigned(self):
        s = snapshot(); s['documents']['users/' + A['uid']] = {'accountId': A['accountId'], 'role': 'removed'}
        with self.assertRaises(ValueError): r.diagnose(m, s)

    def test_membership_and_farm_missing_stop(self):
        for key in ('groups/' + A['groupId'], 'groups/' + A['groupId'] + '/users/' + A['accountId']):
            s = snapshot(); s['documents'][key] = None
            with self.assertRaises(ValueError): r.diagnose(m, s)

    def test_exact_account_root_query_mask_limit_no_group_query(self):
        q = r.query_body(A['accountId'])['structuredQuery']
        self.assertEqual(q['from'], [{'collectionId': 'users'}]); self.assertEqual(q['limit'], 2)
        self.assertEqual(q['where']['fieldFilter']['value'], {'stringValue': A['accountId']})
        self.assertEqual(q['where']['fieldFilter']['op'], 'EQUAL')
        self.assertEqual({x['fieldPath'] for x in q['select']['fields']}, {'accountId', 'role'})

    def test_unique_candidate_changes_only_profile(self):
        a = r.select_profile(m, A, [doc()])
        self.assertEqual(a, {**A, 'uid': 'player-profile'}); self.assertEqual(A['uid'], 'admin-auth-uid')

    def test_no_duplicate_removed_foreign_nested_or_empty_candidate(self):
        bad = doc(); bad['document']['name'] = r.BASE + 'groups/group/users/player'
        for rows in ([], [doc(), doc('another')], [doc(account='other')], [doc(role='removed')], [bad], [doc(uid='')]):
            with self.assertRaises(ValueError): r.select_profile(m, A, rows)

    def test_fixed_original_reviewer(self):
        self.assertEqual(m.CANDIDATE, '19002b89d2a5bfe6874ffc8b3a95f62253a9b837')


if __name__ == '__main__': unittest.main()
