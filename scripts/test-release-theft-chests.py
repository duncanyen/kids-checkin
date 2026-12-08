"""Offline tests for the fixed-source theft chest deployment. No real cloud calls."""
import ast,builtins,contextlib,copy,hashlib,importlib.util,io,json,os,subprocess,symtable,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('theft_release',ROOT/'scripts/release-theft-chests.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
class ZipHelper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:R.sha(z.read(n)) for n in z.namelist()}
class Checks(unittest.TestCase):
 def test_globals_scope_and_frontend(self):
  self.assertEqual(R.PROJECT,'homebasedb');self.assertEqual(R.TARGETS,[(r,'gameOpsFarmTransaction') for r in ['asia-east1','asia-southeast1']]);self.assertEqual(len(R.PLAYER_FILES),3)
  tree=symtable.symtable((ROOT/'scripts/release-theft-chests.py').read_text(),'release','exec');defined={s.get_name() for s in tree.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__name__','__file__'}
  def check(t):
   for symbol in t.get_symbols():
    if symbol.is_global() and symbol.is_referenced():self.assertIn(symbol.get_name(),defined,(t.get_name(),symbol.get_name()))
   for child in t.get_children():check(child)
  check(tree)
  for f,h in R.PLAYER_FILES.items():self.assertEqual(R.sha((ROOT/f).read_bytes()),h)
  self.assertEqual(R.SPEC['verification']['sourceSha256'],R.sha((ROOT/'game-admin/functions/theft-chests.cjs').read_bytes()))
 def test_patch_retains_live_cards_playtime_combat_and_all_unrelated_files(self):
  files={f:subprocess.check_output(['git','-C',str(ROOT),'show','054b57f:game-admin/functions/'+f]) for f in ['farm-transactions.cjs','cards.cjs','chests.cjs']};files['service.cjs']=b'preserve existing playtime and admin service';files['game/raven-core.js']=b'preserve existing combat';buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  new,manifest=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
  with zipfile.ZipFile(io.BytesIO(new)) as z:
   for f,v in files.items():
    if f!='farm-transactions.cjs':self.assertEqual(z.read(f),v)
   self.assertEqual(z.read('theft-chests.cjs'),(ROOT/'game-admin/functions/theft-chests.cjs').read_bytes())
  with self.assertRaises(R.Stop):R.patch_archive(new,R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
 def test_unreviewed_or_missing_card_source_stops(self):
  for files in [{'farm-transactions.cjs':b'unknown'},{'farm-transactions.cjs':b'unknown','cards.cjs':b'module.exports={dropSnapshot}','chests.cjs':b'const cardDropSnapshot=1;module.exports={ownerPath}'}]:
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:
    for f,v in files.items():z.writestr(f,v)
   with self.assertRaises(R.Stop):R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
 def test_entire_prepare_reaches_plan_without_submitting_any_cloud_write(self):
  baseline=subprocess.check_output(['git','-C',str(ROOT),'show','054b57f:game-admin/functions/farm-transactions.cjs']);buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:z.writestr('farm-transactions.cjs',baseline);z.writestr('cards.cjs',b'module.exports={dropSnapshot}');z.writestr('chests.cjs',b'const cardDropSnapshot=1;module.exports={ownerPath}');z.writestr('keep.txt',b'unchanged')
  read_urls=[]
  class Reply:
   def __init__(self,data):self.data=json.dumps(data).encode()
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,limit):return self.data[:limit]
  class Opener:
   def open(self,req,timeout):
    self_test.assertEqual(req.get_method(),'GET');read_urls.append(req.full_url)
    if '/releases/cloud.firestore' in req.full_url:return Reply({'rulesetName':'projects/homebasedb/rulesets/fixed'})
    if '/rulesets/fixed' in req.full_url:return Reply({'source':{'files':[{'content':(ROOT/'rules/firestore.private-farm.candidate.rules').read_text()}]}})
    return Reply({'fields':{}})
  self_test=self
  class W(ZipHelper):
   identity=staticmethod(lambda region,name:'projects/homebasedb/locations/'+region+'/functions/'+name)
   canonical=staticmethod(copy.deepcopy)
   digest=staticmethod(lambda value:R.sha(json.dumps(value,sort_keys=True).encode()))
   save=staticmethod(lambda p,v:p.write_text(json.dumps(v,sort_keys=True)))
   policy=staticmethod(lambda row:'unchanged-policy')
   closed=staticmethod(lambda *args:None)
   run=staticmethod(lambda args:b'{"bindings":[]}')
  rows={W.identity(r,n):{'name':W.identity(r,n),'serviceConfig':{'environmentVariables':{'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true'}}} for r,n in R.TARGETS}
  class Cloud:
   token='not-a-credential';opener=Opener()
   def refresh(self):pass
   def inventory(self):return copy.deepcopy(rows)
   def hosting(self):return {'unchanged':'hosting'}
   def archive(self,row):return buf.getvalue()
   def upload(self,*args):raise AssertionError('prepare cannot upload')
   def request(self,*args,**kwargs):raise AssertionError('prepare cannot submit')
  def admin_prepare(out,w):
   (out/'admin').mkdir();(out/'admin/plan.private.json').write_text('{}')
  with tempfile.TemporaryDirectory() as directory:
   out=Path(directory)/'out';out.mkdir();repo=Path(directory)/'repo';repo.mkdir()
   with mock.patch.multiple(R,load=lambda *args:W(),cloud_client=lambda w:Cloud(),main_ref=lambda w:R.PLAYER_BASE,prepare_player=lambda *args:'a'*40),contextlib.redirect_stdout(io.StringIO()):R.prepare(out,repo)
   plan=json.loads((out/'plan.private.json').read_text());self.assertEqual(len(plan['targets']),2);self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'THEFT_CHEST_PREPARED_NOT_EXECUTED');self.assertFalse(list(out.rglob('*attempt*')))
   self.assertEqual(len(read_urls),10);self.assertTrue(all('/projects/homebasedb/' in url for url in read_urls))
 def test_execution_verifies_both_backends_before_frontend_and_never_retries_uncertain_update(self):
  for fail in [False,True]:
   events=[]
   class W(ZipHelper):
    identity=staticmethod(lambda r,n:'projects/homebasedb/locations/'+r+'/functions/'+n)
    canonical=staticmethod(copy.deepcopy)
    digest=staticmethod(lambda value:R.sha(json.dumps(value,sort_keys=True).encode()))
    policy=staticmethod(lambda row:'policy')
    closed=staticmethod(lambda *args:None)
    reserve=staticmethod(lambda path,data:events.append('reserve:'+path.name))
    save=staticmethod(lambda path,data:path.write_text(json.dumps(data)))
    wait_operation=staticmethod(lambda *args:None)
   rows={W.identity(r,n):{'name':W.identity(r,n),'serviceConfig':{'environmentVariables':{'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true'}}} for r,n in R.TARGETS}
   class Cloud:
    def inventory(self):return copy.deepcopy(rows)
    def hosting(self):return {'same':True}
    def describe(self,r,n):return copy.deepcopy(rows[W.identity(r,n)])
    def upload(self,r,data):events.append('upload:'+r);return {'bucket':'fixed','object':'source'}
    def request(self,url,data,method):events.append('PATCH:'+data['name']);return {'name':'operation'}
   with tempfile.TemporaryDirectory() as d:
    out=Path(d);p={'createdAt':time.time(),'protected':{},'hosting':{'same':True},'controls':{},'main':R.PLAYER_BASE,'targets':[{'region':r,'function':n,'metadataHash':W.digest(rows[W.identity(r,n)]),'policyHash':'policy'} for r,n in R.TARGETS]}
    for r,n in R.TARGETS:(out/(r+'-'+n+'-new.zip')).write_bytes(b'new source')
    def verify(*args):
     events.append('verify')
     if fail:raise R.Stop('UNCERTAIN_DEPLOYMENT_POSTCHECK_ONLY')
    with mock.patch.multiple(R,bindings=lambda out:(p,W()),cloud_client=lambda w:Cloud(),controls=lambda *args:{},main_ref=lambda w:R.PLAYER_BASE,verify=verify,backend_checks=lambda *args:([{'verified':True},{'verified':True}],True,True),publish_player=lambda *args:events.append('publish'),public_check=lambda w:[{'matches':True}],postcheck=lambda *args:True),mock.patch.dict(os.environ,{'NEXUS_THEFT_CHEST_RELEASE_APPROVAL':'APPROVE_THEFT_CHEST_TWO_FARM_FUNCTIONS_THEN_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
     if fail:
      with self.assertRaises(R.Stop):R.execute(out)
     else:self.assertTrue(R.execute(out))
    patches=[e for e in events if e.startswith('PATCH:')];self.assertEqual(len(patches),1 if fail else 2)
    if fail:self.assertNotIn('publish',events)
    else:self.assertGreater(events.index('publish'),max(i for i,e in enumerate(events) if e=='verify'))
if __name__=='__main__':unittest.main()
