"""Offline boundaries for the Dec7 release; no GCP credentials or production mutations."""
import copy,importlib.util,io,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
M=module('dec7_release',ROOT/'scripts/release-weekly-rankings-20261207.py');W=module('metadata',ROOT/'scripts/release-weekly-rankings-20261130.py')
def source(commit,path):return subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT)
def archive(text):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:z.writestr('game/ranking-core.js',text);z.writestr('cards.cjs',b'preserve live card system');z.writestr('farm-combat.cjs',b'preserve combat code')
 return b.getvalue()
def index(field,ready=False):
 return {'name':'projects/homebasedb/databases/(default)/collectionGroups/users/fields/'+field,'ttlConfig':{'state':'ACTIVE'},'indexConfig':{'indexes':[{'queryScope':'COLLECTION','fields':[{'fieldPath':field,'order':'ASCENDING'}],'state':'READY'},{'queryScope':'COLLECTION','fields':[{'fieldPath':field,'arrayConfig':'CONTAINS'}],'state':'READY'}]+([{'queryScope':'COLLECTION_GROUP','fields':[{'fieldPath':field,'order':'DESCENDING'}],'state':'READY'}] if ready else [])}}
class Tests(unittest.TestCase):
 def test_only_five_ranking_lines_change_all_four_targets(self):
  old=source('111b2b6','js/farm/ranking-core.js');expected=source(M.COMMIT,'js/farm/ranking-core.js')
  self.assertEqual(len(M.TARGETS),4)
  for _,name in M.TARGETS:
   changed,manifest=M.patch_archive(archive(old),M.SPEC['patches'],W,name)
   with zipfile.ZipFile(io.BytesIO(changed)) as z:
    self.assertEqual(z.read('game/ranking-core.js'),expected);self.assertEqual(z.read('cards.cjs'),b'preserve live card system');self.assertEqual(z.read('farm-combat.cjs'),b'preserve combat code')
   with self.assertRaisesRegex(M.Stop,'UNREVIEWED_SOURCE_CONTEXT'):M.patch_archive(changed,M.SPEC['patches'],W,name)
 def test_older_announcement_monster_list_preserved(self):
  old=source('111b2b6','js/farm/ranking-core.js').replace(b",'raven'",b'');changed,_=M.patch_archive(archive(old),M.SPEC['patches'],W,'gameOpsAnnouncements')
  with zipfile.ZipFile(io.BytesIO(changed)) as z:
   after=z.read('game/ranking-core.js');self.assertNotIn(b"'raven'",after);self.assertIn(b'stolenEggs20261207',after)
 def test_unknown_source_aborts_without_output(self):
  with self.assertRaisesRegex(M.Stop,'UNREVIEWED_SOURCE_CONTEXT'):M.patch_archive(archive(b'unknown config'),M.SPEC['patches'],W,'gameOpsFarmTransaction')
 def test_new_indexes_preserve_collection_array_and_ttl(self):
  current={f:index(f) for f in M.FIELDS};baseline=copy.deepcopy(current);mutations=[]
  def request(cloud,field,body=None):
   if body:
    mutations.append((field,body));self.assertEqual(set(body),{'name','indexConfig'})
    current[field]['indexConfig']['indexes']=[{**x,'state':'READY'} for x in body['indexConfig']['indexes']];return {'name':'projects/homebasedb/databases/(default)/operations/test'}
   return copy.deepcopy(current[field])
  with tempfile.TemporaryDirectory() as td,patch.object(M,'index_request',side_effect=request):
   M.ensure_indexes(Path(td),{'indexes':baseline},W,object())
   self.assertTrue(M.indexes_ready(object()));self.assertEqual([f for f,_ in mutations],M.FIELDS)
  for f in M.FIELDS:
   self.assertEqual(current[f]['ttlConfig'],baseline[f]['ttlConfig']);self.assertEqual(M.index_definitions(current[f],f)[:2],M.index_definitions(baseline[f],f))
 def test_existing_ready_indexes_are_read_only(self):
  current={f:index(f,True) for f in M.FIELDS}
  with tempfile.TemporaryDirectory() as td,patch.object(M,'index_request',side_effect=lambda c,f,body=None:copy.deepcopy(current[f]) if body is None else self.fail('must not patch existing READY')):
   M.ensure_indexes(Path(td),{'indexes':copy.deepcopy(current)},W,object());self.assertFalse(list(Path(td).glob('*attempt*')))
 def test_unknown_index_configuration_and_changed_baseline_stop(self):
  f=M.FIELDS[0];row=index(f);row['indexConfig']['indexes'][0]['fields'][0]['order']='UNRECOGNIZED'
  with self.assertRaisesRegex(M.Stop,'UNKNOWN_EXISTING_INDEX_MODE'):M.normalize_indexes(row,f)
  current={k:index(k) for k in M.FIELDS};baseline=copy.deepcopy(current);current[f]['indexConfig']['indexes'].pop()
  with tempfile.TemporaryDirectory() as td,patch.object(M,'index_request',side_effect=lambda c,k,body=None:copy.deepcopy(current[k]) if body is None else self.fail('must not patch')):
   with self.assertRaisesRegex(M.Stop,'INDEX_CONFIG_CHANGED'):M.ensure_indexes(Path(td),{'indexes':baseline},W,object())
 def test_two_exact_player_files_and_current_ui_remain_base(self):
  self.assertEqual(set(M.PLAYER_FILES),{'js/farm/ranking-core.js','js/farm/client-release.js'})
  for f,h in M.PLAYER_FILES.items():self.assertEqual(M.sha(source(M.COMMIT,f)),h)
  self.assertEqual(M.PLAYER_BASE,'3fa29131fcaf05360bc5a06af4f3bb1fb606cb10')
  self.assertEqual(source(M.COMMIT,'js/farm/cards-ui.js'),source(M.PLAYER_BASE,'js/farm/cards-ui.js'))
if __name__=='__main__':unittest.main()
