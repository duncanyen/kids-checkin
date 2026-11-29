import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('review', Path(__file__).parents[1] / 'scripts/build-b2-b3-review.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)

class Tests(unittest.TestCase):
    def test_separate_artifacts_exact_scope_and_paused_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            plan = review.build(out)
            self.assertFalse(plan['deploymentExecuted'])
            self.assertEqual(len(plan['b2']['functions']), 8)
            self.assertEqual(plan['b2']['parameters']['NEXUS_REFINEMENT_STATISTICS_ENABLED'], 'false')
            self.assertTrue(all(v is False for v in plan['b2']['playerFlags'].values()))
            self.assertEqual(set(json.loads((out / 'b2/firebase.json').read_text())), {'functions'})
            self.assertEqual(set(json.loads((out / 'b3/firebase.json').read_text())), {'hosting'})
            selector = plan['b2']['commandAfterApproval'][-1]
            self.assertEqual(selector.count('functions:nexus-ops:'), 8)
            self.assertNotIn('gameOpsAdmin', selector)
            self.assertNotIn('--force', plan['b2']['commandAfterApproval'])
            self.assertEqual(len(plan['b3']['expectedSiteFiles']), 10)
            self.assertEqual(plan['b3']['commandAfterApproval'][-1], '--only=hosting:nexus-game-admin')
            self.assertEqual(plan['b2']['approval'], 'NOT_GRANTED')
            self.assertEqual(plan['b3']['approval'], 'NOT_GRANTED')
    def test_generated_helpers_match_existing_packager_and_pinned_sources(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            review.build(out)
            self.assertEqual((out / 'b2/functions/game/combat-damage.js').read_bytes(), review.source('js/farm/combat-damage.js'))
            self.assertEqual((out / 'b2/functions/identity-domain.cjs').read_bytes(), review.source('functions/identity-domain.cjs'))
            self.assertEqual((out / 'b2/functions/refinement-observers.cjs').read_bytes(), review.source('game-admin/functions/refinement-observers.cjs'))
            rc = json.loads((out / 'b3/.firebaserc').read_text())
            self.assertEqual(rc['targets']['homebasedb']['hosting']['nexus-game-admin'], ['homebasedb'])
    def test_changed_flag_rejected(self):
        original = review.source
        def changed(path):
            data = original(path)
            return data.replace(b'const weaponRefinementEnabled=false;', b'const weaponRefinementEnabled=true;') if path.endswith('weapon-instance-config.cjs') else data
        with tempfile.TemporaryDirectory() as d, patch.object(review, 'source', side_effect=changed):
            with self.assertRaises(ValueError):
                review.build(d)
    def test_nonempty_directory_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'keep.txt'
            p.write_text('keep')
            with self.assertRaises(ValueError):
                review.build(d)
            self.assertEqual(p.read_text(), 'keep')

if __name__ == '__main__':
    unittest.main()
