"""Offline tests for the fixed-source theft chest deployment. No real cloud calls."""
import ast,base64,builtins,contextlib,copy,hashlib,importlib.util,io,json,os,subprocess,symtable,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('capybara_release',ROOT/'scripts/release-capybara-current.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
class ZipHelper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:R.sha(z.read(n)) for n in z.namelist()}
def baseline_files():
 base=Path(os.environ.get('CAPYBARA_RELEASE_TEST_BASELINE','/tmp/theft-chest-validation/game-admin/functions'))
 files={f:(base/f).read_bytes() for f in [*R.SPEC['patches'],'theft-chests.cjs','playtime.cjs','service.cjs','cards.cjs','reporting.cjs']}
 files['game/ranking-core.js']=subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':js/farm/ranking-core.js'])
 return files
class Checks(unittest.TestCase):
 def test_globals_scope_and_frontend(self):
  self.assertEqual(R.PROJECT,'homebasedb');self.assertEqual(R.TARGETS,[(r,n) for r in ['asia-east1','asia-southeast1'] for n in ['gameOpsFarmTransaction','gameOpsAdmin','gameOpsRedeem','gameOpsDailyChallenges']]);self.assertEqual(len(R.PLAYER_FILES),26)
  tree=symtable.symtable((ROOT/'scripts/release-capybara-current.py').read_text(),'release','exec');defined={s.get_name() for s in tree.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__name__','__file__'}
  def check(t):
   for symbol in t.get_symbols():
    if symbol.is_global() and symbol.is_referenced():self.assertIn(symbol.get_name(),defined,(t.get_name(),symbol.get_name()))
   for child in t.get_children():check(child)
  check(tree)
  for f,h in R.PLAYER_FILES.items():self.assertEqual(R.sha((ROOT/f).read_bytes()),h)

 def test_patch_preserves_existing_theft_playtime_and_card_sources(self):
  files=baseline_files();buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  new,manifest=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
  with zipfile.ZipFile(io.BytesIO(new)) as z:
   self.assertEqual(set(z.namelist()),set(files))
   for f in ['theft-chests.cjs','playtime.cjs','service.cjs','cards.cjs','reporting.cjs']:self.assertEqual(z.read(f),files[f])
   self.assertIn(b'capybaraOranges',z.read('farm-transactions.cjs'));self.assertIn(b'theft-chests.cjs',z.read('farm-transactions.cjs'))
  with self.assertRaises(R.Stop):R.patch_archive(new,R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
 def test_reporting_is_preserved_even_when_live_reporting_layout_has_changed(self):
  self.assertNotIn('reporting.cjs',R.SPEC['patches'])
  for targets in R.SPEC['targetFiles'].values():self.assertNotIn('reporting.cjs',targets)
  files=baseline_files();files['reporting.cjs']=b'// changed live report implementation\nmodule.exports={version:2030};\n';buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  patched,_=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
  with zipfile.ZipFile(io.BytesIO(patched)) as z:self.assertEqual(z.read('reporting.cjs'),files['reporting.cjs'])
 def test_ranking_patch_only_adds_capybara_and_preserves_live_period_fields_and_text(self):
  chunks=R.SPEC['patches']['game/ranking-core.js'];self.assertEqual(len(chunks),1)
  before,after=chunks[0]['before'],chunks[0]['after'];self.assertTrue(before.startswith('export const RANKING_MONSTERS'))
  source=baseline_files()['game/ranking-core.js'].decode()
  for ranking in [source,source.replace('2026-12-07','2030-01-01').replace('2026-12-14','2030-01-08').replace('20261207','20300101')]:
   files=baseline_files();files['game/ranking-core.js']=ranking.encode();buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:
    for f,v in files.items():z.writestr(f,v)
   patched,_=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
   with zipfile.ZipFile(io.BytesIO(patched)) as z:
    actual=z.read('game/ranking-core.js').decode();self.assertEqual(actual,ranking.replace(before,after,1));self.assertEqual(actual.replace(after,before,1),ranking)
    url='data:text/javascript;base64,'+base64.b64encode(actual.encode()).decode()
    javascript="const m=await import("+json.dumps(url)+");const f={[m.MONSTER_RANKING_FIELD]:4};const p=m.monsterRankingPatch(f,{monster:'capybara',now:m.THEFT_RANKING_START+3600000,publicVillage:true});if(p['farm.'+m.MONSTER_RANKING_FIELD]!==5)throw Error('capybara must count in the preserved contest');"
    subprocess.run(['node','--input-type=module','-e',javascript],check=True,capture_output=True)
 def test_noncombat_functions_preserve_older_unrelated_combat_sources(self):
  for name in ['gameOpsAdmin','gameOpsRedeem','gameOpsDailyChallenges']:
   files=baseline_files()
   for f in ['game/ranking-core.js','farm-combat.cjs','farm-transactions.cjs']:
    files[f]=b'// older live version preserved verbatim\n'
   if name!='gameOpsAdmin':
    for f in ['game/combat-rules.js','refinement-stone-rewards.cjs']:
     files[f]=b'// older noncombat version preserved verbatim\n'
   files['game/inventory-core.js']=files['game/inventory-core.js'].replace(b"'kingbow',",b'')
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:
    for f,v in files.items():z.writestr(f,v)
   patched,_=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,name)
   with zipfile.ZipFile(io.BytesIO(patched)) as z:
    for f,v in files.items():
     if f not in R.SPEC['targetFiles'][name]:self.assertEqual(z.read(f),v,(name,f))
    self.assertIn(b"'capybaraOranges'",z.read('game/inventory-core.js'))
    self.assertNotIn(b"'kingbow'",z.read('game/inventory-core.js'))
 def test_unknown_or_missing_source_is_rejected(self):
  for missing in [False,True]:
   files=baseline_files()
   if missing:files.pop('farm-transactions.cjs')
   else:files['farm-transactions.cjs']=b'unknown backend'
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:
    for f,v in files.items():z.writestr(f,v)
   with self.assertRaises(R.Stop):R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsFarmTransaction')
 def test_entire_prepare_reaches_plan_without_submitting_any_cloud_write(self):
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in baseline_files().items():z.writestr(f,v)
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
   plan=json.loads((out/'plan.private.json').read_text());self.assertEqual(len(plan['targets']),8);self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'CAPYBARA_RELEASE_PREPARED_NOT_EXECUTED');self.assertFalse(list(out.rglob('*attempt*')))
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
    with mock.patch.multiple(R,bindings=lambda out:(p,W()),cloud_client=lambda w:Cloud(),controls=lambda *args:{},main_ref=lambda w:R.PLAYER_BASE,verify=verify,backend_checks=lambda *args:([{'verified':True} for _ in R.TARGETS],True,True),publish_player=lambda *args:events.append('publish'),public_check=lambda w:[{'matches':True}],postcheck=lambda *args:True),mock.patch.dict(os.environ,{'NEXUS_CAPYBARA_RELEASE_APPROVAL':'APPROVE_CAPYBARA_EIGHT_FUNCTIONS_THEN_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
     if fail:
      with self.assertRaises(R.Stop):R.execute(out)
     else:self.assertTrue(R.execute(out))
    patches=[e for e in events if e.startswith('PATCH:')];self.assertEqual(len(patches),1 if fail else 8)
    if fail:self.assertNotIn('publish',events)
    else:self.assertGreater(events.index('publish'),max(i for i,e in enumerate(events) if e=='verify'))
if __name__=='__main__':unittest.main()
