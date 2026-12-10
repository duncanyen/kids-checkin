"""Offline bounded Hosting lifecycle tests. No credentials or cloud requests."""
import builtins,contextlib,copy,gzip,hashlib,importlib.util,io,json,os,subprocess,symtable,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('release',ROOT/'scripts/release-admin-playtime-sort.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
def source():
 return {'playtime.js':subprocess.check_output(['git','-C',str(ROOT),'show','154ca3e97513802e2ab1e5a40e5c5217a1ace80a:game-admin/site/playtime.js']),
 'management.js':b"import {createPlaytimeUI} from './playtime.js?v=old';\n// retain live admin card mutation and current reports\n",
 'app.js':b"import {createManagementUI} from './management.js?v=player-cards-v1';\n// retain live gift card fields and configuration editors\n",
 'index.html':b'<html><script type="module" src="app.js?v=player-cards-v1"></script><div>retain-current-navigation</div></html>'}
class Checks(unittest.TestCase):
 def test_global_names_and_reviewed_source_bindings(self):
  t=symtable.symtable((ROOT/'scripts/release-admin-playtime-sort.py').read_text(),'release','exec');defined={s.get_name()for s in t.get_symbols()if s.is_assigned()or s.is_imported()or s.is_namespace()}|set(dir(builtins))|{'__file__','__name__'}
  def visit(t):
   for s in t.get_symbols():
    if s.is_referenced()and s.is_global():self.assertIn(s.get_name(),defined,(t.get_name(),s.get_name()))
   for c in t.get_children():visit(c)
  visit(t)
  m=json.loads((ROOT/'scripts/admin-playtime-sort-hosting-patches.json').read_text());self.assertEqual(R.PATCHES,m['patches']);self.assertEqual(R.sha(source()['playtime.js']),m['reviewedPlaytimeBeforeSha256'])
  self.assertEqual(R.apply_patch('playtime.js',source()['playtime.js']),(ROOT/'game-admin/site/playtime.js').read_bytes())
 def test_bounded_overlays_keep_all_unrelated_current_admin_content(self):
  for name,before in source().items():
   result=R.apply_patch(name,before+b'\n// live-extra-preserved\n');self.assertTrue(result.endswith(b'// live-extra-preserved\n'))
   if name!='playtime.js':self.assertIn(b'retain',result);self.assertIn(b'20261210-playtime-sort-v1',result)
  with self.assertRaises(R.Stop):R.apply_patch('styles.css',b'body{}')
 def test_unknown_or_duplicated_context_stops(self):
  with self.assertRaises(R.Stop):R.apply_patch('playtime.js',b'unknown')
  with self.assertRaises(R.Stop):R.apply_patch('management.js',source()['management.js']*2)
  with self.assertRaises(R.Stop):R.apply_patch('playtime.js',R.apply_patch('playtime.js',source()['playtime.js']))
 def scenario(self,mode):
  with tempfile.TemporaryDirectory()as directory:
   home=Path(directory);out=home/'out';out.mkdir();original=source();baseline={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/old'}}
   oldfiles={'/'+n:'a'*64 for n in original};oldfiles.update({'/styles.css':'b'*64,'/other-report.js':'c'*64,'/runtime.js':'d'*64});config={'headers':[{'glob':'**','headers':{'X-Frame-Options':'DENY'}}],'rewrites':[{'glob':'**','path':'/index.html'}]};initial=copy.deepcopy(config)
   state={'live':baseline,'files':oldfiles,'version':{'status':'FINALIZED','config':config}};events=[]
   def api(path,body=None,method=None,raw=False):
    if body is None:return state['version']
    events.append((path,copy.deepcopy(body)))
    if mode=='uncertain' and path=='sites/homebasedb/versions':raise R.Stop('HTTP_TIMEOUT')
    if path=='sites/homebasedb/versions':return {'name':'sites/homebasedb/versions/new'}
    if path.endswith(':populateFiles'):
     state['files']=body['files'];return {'uploadRequiredHashes':['e'*64] if mode=='unexpected-upload' else []}
    if '/releases?' in path:state['live']={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/new'}}
    return {}
   def public(n):return original[n] if state['live']==baseline else (out/'after'/n).read_bytes()
   with mock.patch.multiple(R,live=lambda:state['live'],api=api,file_map=lambda n:state['files'],public=public),mock.patch.object(Path,'home',return_value=home),contextlib.redirect_stdout(io.StringIO()):
    R.prepare(out);plan=R.validate(out);self.assertFalse(events);self.assertEqual(set(plan['changedFiles']),set(original));self.assertEqual(plan['files']['/other-report.js'],'c'*64);self.assertEqual(plan['files']['/styles.css'],'b'*64)
    if mode=='tamper':
     (out/'after/playtime.js').write_bytes(b'tamper')
     with self.assertRaises(R.Stop):R.validate(out)
     return
    if mode=='drift':state['live']={'changed':True}
    with mock.patch.dict(os.environ,{'NEXUS_ADMIN_PLAYTIME_SORT_APPROVAL':'APPROVE_ADMIN_PLAYTIME_SORT_FOUR_HOSTING_FILES'}):
     if mode=='success':self.assertTrue(R.execute(out))
     else:
      with self.assertRaises(R.Stop):R.execute(out)
    self.assertEqual(state['version']['config'],initial)
    releases=[e for e in events if '/releases?' in e[0]]
    self.assertEqual(len(releases),1 if mode=='success' else 0)
    marker=home/'.nexus-admin-playtime-sort-v1-attempt.json'
    if mode=='drift':self.assertFalse(marker.exists());self.assertFalse(events)
    else:
     self.assertTrue(marker.exists());before=len(events)
     with mock.patch.dict(os.environ,{'NEXUS_ADMIN_PLAYTIME_SORT_APPROVAL':'APPROVE_ADMIN_PLAYTIME_SORT_FOUR_HOSTING_FILES'}),self.assertRaises((FileExistsError,R.Stop)):R.execute(out)
     self.assertEqual(len(events),before,'existing attempt must never resubmit')
    if mode=='success':
     report=json.loads((out/'postcheck.json').read_text());self.assertEqual(report['status'],'ADMIN_PLAYTIME_SORT_RELEASE_VERIFIED');self.assertFalse(report['playerDataWrites']);self.assertFalse(report['automaticRetry']);self.assertFalse(report['functionsDeploymentExecuted']);self.assertEqual(report['rollbackVersion'],'sites/homebasedb/versions/old')
 def test_prepare_then_single_release_preserves_current_config_and_other_files(self):self.scenario('success')
 def test_uncertain_version_creation_is_never_resubmitted(self):self.scenario('uncertain')
 def test_unexpected_unchanged_file_upload_blocks_release(self):self.scenario('unexpected-upload')
 def test_live_drift_blocks_all_mutations(self):self.scenario('drift')
 def test_tampered_prepared_file_blocks_execution(self):self.scenario('tamper')
if __name__=='__main__':unittest.main()
