"""Offline source preservation tests; no Cloud credentials or network required."""
import importlib.util,json,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('overlay',ROOT/'scripts/prepare-araucana-source.py');M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
BASE='0e2c9f1e48dd1362a6237df36db844ee0da9a1e4'
class Checks(unittest.TestCase):
 def seed(self,source):
  source.mkdir()
  for target,name in {'game/poultry.js':'js/farm/poultry.js','game/inventory-core.js':'js/farm/inventory-core.js','game/save-core.js':'js/farm/save-core.js','domain.cjs':'game-admin/functions/domain.cjs'}.items():
   p=source/target;p.parent.mkdir(exist_ok=True);p.write_bytes(subprocess.check_output(['git','-C',str(ROOT),'show',BASE+':'+name]))
  (source/'service.cjs').write_text('// current live card-management, combat and playtime integrations\n')
  (source/'domain.cjs').write_text((source/'domain.cjs').read_text()+'\n// unrelated current-live additions\n')
 def test_local_overlay_preserves_unrelated_modules_and_existing_live_additions(self):
  with tempfile.TemporaryDirectory() as d:
   source=Path(d)/'source';out=Path(d)/'out';self.seed(source);before={str(p.relative_to(source)):p.read_bytes()for p in source.rglob('*')if p.is_file()}
   report=M.prepare(source,out);self.assertFalse(report['productionWrites']);self.assertEqual(len(report['changedFiles']),4)
   self.assertEqual((out/'service.cjs').read_bytes(),before['service.cjs']);self.assertTrue((out/'domain.cjs').read_text().endswith('// unrelated current-live additions\n'))
   for p,data in before.items():self.assertEqual((source/p).read_bytes(),data)
   self.assertIn("eggPrice: 160",(out/'game/poultry.js').read_text())
   with self.assertRaises(ValueError):M.prepare(out,Path(d)/'repeat')
 def test_unknown_source_fails_before_output_creation(self):
  with tempfile.TemporaryDirectory() as d:
   source=Path(d)/'source';out=Path(d)/'out';self.seed(source);(source/'game/poultry.js').write_text('unknown')
   with self.assertRaises(ValueError):M.prepare(source,out)
   self.assertFalse(out.exists())
if __name__=='__main__':unittest.main()
