import ast,hashlib,importlib.util,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('stone_review',ROOT/'scripts/review-single-farm-stones.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def test_validator_and_analyzer_pins_match_actual_local_sources(self):
  for rel,h in m.VALIDATORS.items():self.assertEqual(hashlib.sha256((ROOT/rel).read_bytes()).hexdigest(),h)
  self.assertEqual(hashlib.sha256((ROOT/'scripts/lib/stone-opening-review.cjs').read_bytes()).hexdigest(),m.ANALYZER_SHA)
 def test_stone_public_files_match_reviewed_player_sources(self):
  for rel,h in m.PUBLIC.items():self.assertEqual(hashlib.sha256((ROOT/rel).read_bytes()).hexdigest(),h)
 def test_both_embedded_node_programs_parse_without_executing_any_sdk_or_network(self):
  tree=ast.parse((ROOT/'scripts/review-single-farm-stones.py').read_text());count=0
  for n in ast.walk(tree):
   if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='js' for t in n.targets):
    p=subprocess.run(['node','--check'],input=ast.literal_eval(n.value),text=True,capture_output=True);self.assertEqual(p.returncode,0,p.stderr);count+=1
  self.assertEqual(count,2)
 def test_unknown_original_reader_stops_before_node_or_cloud(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);bad=p/'reader.py';bad.write_text('raise Exception("must not execute")');args=type('Args',(),{'original_review':bad,'prepared_dir':p/'missing','output':p/'out'})()
   with self.assertRaisesRegex(ValueError,'PINNED_INPUT_MISMATCH'):m.review(args)
   self.assertFalse(args.output.exists())
 def test_cli_has_no_apply_publish_or_scope_override(self):
  p=subprocess.run(['python3',str(ROOT/'scripts/review-single-farm-stones.py'),'--help'],capture_output=True,text=True);self.assertEqual(p.returncode,0)
  for flag in ['--apply','--publish','--project','--scope-file']:self.assertNotIn(flag,p.stdout)
  p=subprocess.run(['python3',str(ROOT/'scripts/review-single-farm-stones.py'),'--apply'],capture_output=True,text=True);self.assertEqual(p.returncode,2)
if __name__=='__main__':unittest.main()
