"""Offline release boundary and Hosting overlay tests. Never access production."""
import contextlib,copy,gzip,hashlib,importlib.util,io,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
M=module('cards_release',ROOT/'scripts/release-card-collection.py')
W=module('cards_metadata',ROOT/'scripts/release-weekly-rankings-20261130.py')
def original(commit,path):return subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT)
def source_path(path):return 'js/farm/'+path[5:] if path.startswith('game/') else 'game-admin/functions/'+path

def archive(name,commit=None):
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
  for path in M.SPEC['targetFiles'][name]:z.writestr(path,original(commit or M.SPEC['patchBaseCommit'],source_path(path)))
  z.writestr('unrelated-live-module.cjs',b'preserve deployed battle and reward settings\n')
 return buf.getvalue()
class ReleaseTests(unittest.TestCase):
 def test_exact_eight_functions_preserve_unrelated_files_and_rebuild_deterministically(self):
  self.assertEqual(len(M.TARGETS),8)
  for _,name in M.TARGETS:
   before=archive(name);after,manifest=M.patch_archive(before,M.SPEC['patches'],W,name)
   with zipfile.ZipFile(io.BytesIO(after)) as z:
    for file in M.SPEC['targetFiles'][name]+list(M.SPEC['newFiles']):self.assertEqual(z.read(file),original(M.COMMIT,source_path(file)),(name,file))
    self.assertEqual(z.read('unrelated-live-module.cjs'),b'preserve deployed battle and reward settings\n')
   with patch.object(zipfile.time,'localtime',return_value=(2028,1,1,0,0,0,0,0,0)):
    rebuilt,_=M.patch_archive(before,M.SPEC['patches'],W,name)
   self.assertEqual(after,rebuilt)
   with self.assertRaisesRegex(M.Stop,'ALREADY_EXISTS'):M.patch_archive(after,M.SPEC['patches'],W,name)
 def test_older_reward_services_compatible(self):
  for name in ['gameOpsRedeem','gameOpsDailyChallenges']:
   after,_=M.patch_archive(archive(name,'19002b89d2a5bfe6874ffc8b3a95f62253a9b837'),M.SPEC['patches'],W,name)
   with zipfile.ZipFile(io.BytesIO(after)) as z:self.assertIn(b'trustedFarm',z.read('service.cjs'))
 def test_unknown_source_aborts_before_mutation(self):
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:z.writestr('service.cjs',b'unknown')
  with self.assertRaisesRegex(M.Stop,'SOURCE_MODULE_MISSING'):M.patch_archive(buf.getvalue(),M.SPEC['patches'],W,'gameOpsAdmin')
  data=archive('gameOpsAdmin');buf=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(data)) as old,zipfile.ZipFile(buf,'w') as z:
   for n in old.namelist():z.writestr(n,old.read(n).replace(b"if(action==='dashboard')return dashboard();",b'// unknown modified admin dispatcher'))
  with self.assertRaisesRegex(M.Stop,'UNREVIEWED_SOURCE_CONTEXT'):M.patch_archive(buf.getvalue(),M.SPEC['patches'],W,'gameOpsAdmin')
 def test_twelve_pinned_player_files_and_rules(self):
  self.assertEqual(len(M.PLAYER_FILES),12)
  for path,h in M.PLAYER_FILES.items():self.assertEqual(M.sha(original(M.COMMIT,path)),h)
  self.assertEqual(M.SPEC['rulesSha256'],M.sha(original(M.COMMIT,'rules/firestore.private-farm.candidate.rules')))
 def test_exact_admin_variants_preserve_existing_report_and_css(self):
  with tempfile.TemporaryDirectory() as td:
   h=M.admin_helper(Path(td))
   for commit in ['7209a85730d6d42b1c067e8f6f9fd9700f9b5d38',M.SPEC['patchBaseCommit']]:
    for name,variants in h.VARIANTS.items():
     old=original(commit,'game-admin/site/'+name);new=variants[M.sha(old)]
     self.assertIn('圖鑑卡',new)
     if name=='management.js':self.assertEqual(old.decode().splitlines()[:2],new.splitlines()[:2])
     if name=='index.html':self.assertEqual(old.decode().split('styles.css?v=')[1].split('"')[0],new.split('styles.css?v=')[1].split('"')[0])
     self.assertNotEqual(M.sha(old),M.sha(new.encode()))
 def test_hosting_overlay_release_preserves_every_other_live_file_and_security_config(self):
  with tempfile.TemporaryDirectory() as td:
   root=Path(td);h=M.admin_helper(root);folder=root/'admin';folder.mkdir()
   current={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/old'},'name':'old-release'}
   baseline=copy.deepcopy(current);old_files={'/'+n:'a'*64 for n in h.VARIANTS};old_files['/report.js']='b'*64;old_files['/refinement.js']='c'*64
   config={'headers':[{'glob':'**','headers':{'X-Frame-Options':'DENY'}}],'rewrites':[{'glob':'/api','function':'gameOpsAdmin'}]}
   state={'live':current,'files':copy.deepcopy(old_files),'config':config,'public':{n:original(M.SPEC['patchBaseCommit'],'game-admin/site/'+n) for n in h.VARIANTS},'requests':[]}
   def api(path,body=None,method=None,raw=False):
    state['requests'].append((path,method,body))
    if path.endswith('/versions'):
     self.assertEqual(body,{'config':config});return {'name':'sites/homebasedb/versions/new'}
    if ':populateFiles' in path:
     state['files']=body['files'];return {'uploadRequiredHashes':[]}
    if '?updateMask=status' in path:return {}
    if '/releases?versionName=' in path:
     state['live']={'type':'DEPLOY','name':'new-release','version':{'name':'sites/homebasedb/versions/new'}}
     state['public']={n:(folder/'after'/n).read_bytes() for n in h.VARIANTS};return {}
    return {'status':'FINALIZED','config':config}
   with patch.object(h,'api',side_effect=api),patch.object(h,'live',side_effect=lambda:state['live']),patch.object(h,'file_map',side_effect=lambda _:state['files']),patch.object(h,'public',side_effect=lambda n:state['public'][n]),patch.object(Path,'home',return_value=root),contextlib.redirect_stdout(io.StringIO()):
    h.prepare(folder);plan=h.validate(folder)
    self.assertEqual(plan['files']['/report.js'],old_files['/report.js']);self.assertEqual(plan['files']['/refinement.js'],old_files['/refinement.js'])
    self.assertEqual(plan['config'],config);self.assertEqual(plan['baselineRelease'],baseline)
    self.assertTrue(h.execute(folder))
    with self.assertRaises(FileExistsError):h.reserve(root/'.nexus-card-admin-a8d89c5-attempt.json',{})
    self.assertEqual(sum('/releases?versionName=' in x[0] for x in state['requests']),1)
 def test_config_review_no_activation_writes_and_exact_rates(self):
  cloud=object()
  with patch.object(M,'read_control',return_value=None):self.assertFalse(M.card_status(cloud,True)['enabled'])
  def encode(x):
   if type(x) is bool:return {'booleanValue':x}
   if type(x) is int:return {'integerValue':str(x)}
   if isinstance(x,list):return {'arrayValue':{'values':[encode(v) for v in x]}}
   return {'mapValue':{'fields':{k:encode(v) for k,v in x.items()}}}
  value={'enabled':True,'revision':1,'drops':{'harvest_hen':{'chanceBp':500,'tierWeights':[9000,900,100,0,0]}}}
  with patch.object(M,'read_control',return_value={'fields':encode(value)['mapValue']['fields']}):
   self.assertTrue(M.card_status(cloud)['approvedRates'])
   with self.assertRaisesRegex(M.Stop,'ALREADY_OPEN'):M.card_status(cloud,True)
  value['drops']['harvest_hen']['chanceBp']=10000
  with patch.object(M,'read_control',return_value={'fields':encode(value)['mapValue']['fields']}):
   with self.assertRaisesRegex(M.Stop,'CONFIG_DIFFERS'):M.card_status(cloud)
 def test_rules_unknown_version_stops_read_only(self):
  with patch.object(M,'read_control',side_effect=[{'rulesetName':'projects/homebasedb/rulesets/test'},{'source':{'files':[{'content':'allow all'}]}}]) as read:
   with self.assertRaisesRegex(M.Stop,'RULES_REQUIRE'):M.rules_evidence(object())
   self.assertEqual(read.call_count,2)
if __name__=='__main__':unittest.main()
