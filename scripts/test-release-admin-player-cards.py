"""Offline tests for bounded admin card release. No real cloud calls."""
import ast,base64,builtins,contextlib,copy,hashlib,importlib.util,io,json,os,subprocess,symtable,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('capybara_release',ROOT/'scripts/release-admin-player-cards.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
class ZipHelper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:R.sha(z.read(n)) for n in z.namelist()}
def baseline_files():
 base=Path(os.environ.get('CAPYBARA_RELEASE_TEST_BASELINE','/tmp/clean-card-current-validation/game-admin/functions'))
 files={f:(base/f).read_bytes() for f in [*R.SPEC['patches'],'theft-chests.cjs','playtime.cjs','service.cjs','cards.cjs','reporting.cjs','game/card-catalog.js','farm-combat.cjs','farm-transactions.cjs','encounters.cjs']}
 files['game/ranking-core.js']=subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':js/farm/ranking-core.js'])
 return files
def encode_config(value):
 def encode(v):
  if isinstance(v,bool):return {'booleanValue':v}
  if isinstance(v,(int,float)):return {'doubleValue':v}
  if isinstance(v,str):return {'stringValue':v}
  if isinstance(v,list):return {'arrayValue':{'values':[encode(x) for x in v]}}
  if v is None:return {'nullValue':None}
  return {'mapValue':{'fields':{k:encode(x) for k,x in v.items()}}}
 return {'fields':{k:encode(v) for k,v in value.items()}}
class Checks(unittest.TestCase):
 def test_release_payload_matches_reviewed_source_and_patch_manifests(self):
  manifest=json.loads((ROOT/'scripts/admin-player-cards-patches.json').read_text())
  self.assertEqual(R.SPEC['patches'],manifest)
  for name,source in R.SPEC['newFiles'].items():self.assertEqual(source,(ROOT/'game-admin/functions'/name).read_text())
  with tempfile.TemporaryDirectory() as directory:
   h=R.admin_helper(Path(directory));hosting=json.loads((ROOT/'scripts/admin-player-cards-hosting-patches.json').read_text())
   self.assertEqual(h.PATCHES,hosting['patches']);self.assertEqual(h.STYLE_APPEND,hosting['append']['styles.css'])
 def test_valid_custom_card_pool_is_preserved_without_automatic_activation(self):
  weights=[9000,900,100,0,0]
  values=[{'enabled':False,'drops':{}},
   {'enabled':True,'drops':{'harvest_hen':{'chanceBp':750,'tierWeights':[8500,1000,500,0,0]}}},
   {'enabled':True,'selection':'independent','drops':{'harvest_hen':{'chanceBp':500,'tierWeights':weights},'clean_hen':{'chanceBp':0,'tierWeights':weights}}},
   {'enabled':True,'selection':'shared','drops':{'harvest_hen':{'chanceBp':100,'tierWeights':weights},'clean_hen':{'chanceBp':400,'tierWeights':weights}}}]
  for value in values:
   before=copy.deepcopy(value);raw=encode_config(value)
   with mock.patch.object(R,'read_control',return_value=raw):report=R.card_status(None)
   self.assertEqual(report['drops'],value['drops']);self.assertEqual(report['enabled'],value['enabled']);self.assertEqual(value,before);self.assertFalse(report['approvedRates']);self.assertIn('configurationSha256',report)
 def test_invalid_or_unsupported_card_config_stops_before_deployment(self):
  base={'enabled':True,'selection':'shared','drops':{'harvest_hen':{'chanceBp':750,'tierWeights':[9000,900,100,0,0]}}}
  bad=[]
  for chance in [-1,10001,True,1.5]:
   v=copy.deepcopy(base);v['drops']['harvest_hen']['chanceBp']=chance;bad.append(v)
  v=copy.deepcopy(base);v['drops']['harvest_hen']['tierWeights']=[9000,900,100,1,0];bad.append(v)
  v=copy.deepcopy(base);v['drops']['future_card']=v['drops'].pop('harvest_hen');bad.append(v)
  for v in bad:
   with mock.patch.object(R,'read_control',return_value=encode_config(v)),self.assertRaises(R.Stop):R.card_status(None)
 def test_embedded_hosting_helper_has_no_missing_global_names(self):
  tree=symtable.symtable(R.HOSTING_SOURCE,'hosting','exec');defined={s.get_name() for s in tree.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__name__','__file__'}
  def check(t):
   for symbol in t.get_symbols():
    if symbol.is_global() and symbol.is_referenced():self.assertIn(symbol.get_name(),defined,(t.get_name(),symbol.get_name()))
   for child in t.get_children():check(child)
  check(tree)
 def test_current_capybara_assets_and_gameplay_frontend_are_retained(self):
  manifest=json.loads((ROOT/'assets/farm/cache-manifest.json').read_text())['files']
  for f in ['assets/farm/capybara/v1/sheet.webp','assets/farm/capybara/v1/sheet.json','assets/farm/capybara/v1/orange.webp']:
   self.assertIn(f,manifest)
  for f in ['js/farm/capybara.js','js/farm/VisitScene.js','js/farm/verified-combat.js','js/farm/battle-page-client.js','js/farm/operations-client.js']:
   self.assertEqual((ROOT/f).read_bytes(),subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':'+f]))
 def test_globals_scope_and_frontend(self):
  self.assertEqual(R.PROJECT,'homebasedb');self.assertEqual(R.TARGETS,[(r,n) for r in ['asia-east1','asia-southeast1'] for n in ['gameOpsAdmin','gameOpsRedeem']]);self.assertEqual(len(R.PLAYER_FILES),2)
  tree=symtable.symtable((ROOT/'scripts/release-admin-player-cards.py').read_text(),'release','exec');defined={s.get_name() for s in tree.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__name__','__file__'}
  def check(t):
   for symbol in t.get_symbols():
    if symbol.is_global() and symbol.is_referenced():self.assertIn(symbol.get_name(),defined,(t.get_name(),symbol.get_name()))
   for child in t.get_children():check(child)
  check(tree)
  for f,h in R.PLAYER_FILES.items():self.assertEqual(R.sha((ROOT/f).read_bytes()),h)

 def test_patch_preserves_all_unrelated_sources(self):
  files=baseline_files();buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  for name in ['gameOpsAdmin','gameOpsRedeem']:
   new,manifest=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,name)
   with zipfile.ZipFile(io.BytesIO(new)) as z:
    self.assertEqual(set(z.namelist()),set(files)|set(R.SPEC['newFiles']))
    for f in files:
     if f not in R.SPEC['targetFiles'][name]:self.assertEqual(z.read(f),files[f])
    for f,text in R.SPEC['newFiles'].items():self.assertEqual(z.read(f),text.encode())
   with self.assertRaises(R.Stop):R.patch_archive(new,R.SPEC['patches'],ZipHelper,name)
 def test_reporting_is_preserved_even_when_live_reporting_layout_has_changed(self):
  self.assertNotIn('reporting.cjs',R.SPEC['patches'])
  for targets in R.SPEC['targetFiles'].values():self.assertNotIn('reporting.cjs',targets)
  files=baseline_files();files['reporting.cjs']=b'// changed live report implementation\nmodule.exports={version:2030};\n';buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  patched,_=R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
  with zipfile.ZipFile(io.BytesIO(patched)) as z:self.assertEqual(z.read('reporting.cjs'),files['reporting.cjs'])
 def test_unknown_or_missing_source_is_rejected(self):
  for missing in [False,True]:
   files=baseline_files()
   if missing:files.pop('service.cjs')
   else:files['service.cjs']=b'unknown backend'
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w') as z:
    for f,v in files.items():z.writestr(f,v)
   with self.assertRaises(R.Stop):R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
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
    if req.full_url.endswith('/ops_game_config/cards'):return Reply(encode_config({'enabled':True,'revision':7,'drops':{'harvest_hen':{'chanceBp':750,'tierWeights':[8500,1000,500,0,0]},'clean_hen':{'chanceBp':0,'tierWeights':[10000,0,0,0,0]}}}))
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
   with mock.patch.multiple(R,load=lambda *args:W(),cloud_client=lambda w:Cloud(),main_ref=lambda w:R.PLAYER_BASE,prepare_player=lambda *args:'a'*40,admin_prepare=admin_prepare),contextlib.redirect_stdout(io.StringIO()):R.prepare(out,repo)
   plan=json.loads((out/'plan.private.json').read_text());self.assertEqual(plan['cardConfigBaseline']['drops']['harvest_hen']['chanceBp'],750);self.assertFalse(plan['cardConfigBaseline']['approvedRates']);self.assertEqual(len(plan['targets']),4);self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'ADMIN_PLAYER_CARDS_PREPARED_NOT_EXECUTED');self.assertFalse(list(out.rglob('*attempt*')))
   self.assertEqual(len(read_urls),8);self.assertTrue(all('/projects/homebasedb/' in url for url in read_urls))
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
    out=Path(d);p={'cardConfigBaseline':{},'createdAt':time.time(),'protected':{},'hosting':{'same':True},'controls':{},'main':R.PLAYER_BASE,'targets':[{'region':r,'function':n,'metadataHash':W.digest(rows[W.identity(r,n)]),'policyHash':'policy'} for r,n in R.TARGETS]}
    for r,n in R.TARGETS:(out/(r+'-'+n+'-new.zip')).write_bytes(b'new source')
    def verify(*args):
     events.append('verify')
     if fail:raise R.Stop('UNCERTAIN_DEPLOYMENT_POSTCHECK_ONLY')
    with mock.patch.multiple(R,bindings=lambda out:(p,W()),cloud_client=lambda w:Cloud(),controls=lambda *args:{},main_ref=lambda w:R.PLAYER_BASE,verify=verify,backend_checks=lambda *args:([{'verified':True} for _ in R.TARGETS],True,True),publish_player=lambda *args:events.append('publish'),public_check=lambda w:[{'matches':True}],postcheck=lambda *args:True,card_status=lambda *args:{},admin_validate=lambda *args:True,admin_execute=lambda *args:events.append('admin')),mock.patch.dict(os.environ,{'NEXUS_ADMIN_PLAYER_CARDS_RELEASE_APPROVAL':'APPROVE_ADMIN_PLAYER_CARDS_FOUR_FUNCTIONS_ADMIN_THEN_TWO_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
     if fail:
      with self.assertRaises(R.Stop):R.execute(out)
     else:self.assertTrue(R.execute(out))
    patches=[e for e in events if e.startswith('PATCH:')];self.assertEqual(len(patches),1 if fail else 4)
    if fail:
     self.assertNotIn('publish',events);self.assertNotIn('admin',events)
    else:self.assertGreater(events.index('publish'),max(i for i,e in enumerate(events) if e=='verify'))
 def test_hosting_overlay_preserves_unrelated_admin_features_and_all_other_files(self):
  import gzip
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);h=R.admin_helper(root);out=root/'admin';out.mkdir()
   source={n:subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':game-admin/site/'+n]) for n in ['app.js','management.js','index.html','styles.css']}
   source['app.js']+=b'\n// LIVE_CARD_POOL_EDITOR_RETAINED\n'
   source['management.js']+=b'\n// LIVE_PLAYTIME_REPORT_SORT_RETAINED\n'
   source['styles.css']+=b'\n.live-specific-style{color:red}\n'
   files={'/'+n:'a'*64 for n in source};files['/unrelated.js']='b'*64
   before={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/old'}}
   config={'headers':[{'glob':'**','headers':{'X-Frame-Options':'DENY'}}]}
   state={'live':before,'files':files,'version':{'status':'FINALIZED','config':config}};events=[]
   def api(path,body=None,method=None,raw=False):
    if body is None:return state['version']
    events.append((path,body,method,raw))
    if path=='sites/homebasedb/versions':return {'name':'sites/homebasedb/versions/new'}
    if path.endswith(':populateFiles'):
     state['files']=body['files'];return {'uploadRequiredHashes':[]}
    if '/releases?' in path:state['live']={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/new'}}
    return {}
   def public(n):
    return source[n] if state['live']==before else (out/'after'/n).read_bytes()
   with mock.patch.multiple(h,live=lambda:state['live'],api=api,file_map=lambda n:state['files'],public=public),mock.patch.object(h,'reserve',side_effect=lambda p,v:events.append(('reserve',str(p)))),contextlib.redirect_stdout(io.StringIO()):
    h.prepare(out);plan=h.validate(out)
    self.assertFalse(events);self.assertEqual(set(plan['changedFiles']),set(source));self.assertEqual(plan['files']['/unrelated.js'],'b'*64)
    self.assertIn(b'LIVE_CARD_POOL_EDITOR_RETAINED',(out/'after/app.js').read_bytes())
    self.assertIn(b'LIVE_PLAYTIME_REPORT_SORT_RETAINED',(out/'after/management.js').read_bytes())
    self.assertIn(b'.live-specific-style{color:red}',(out/'after/styles.css').read_bytes())
    self.assertIn(b'player-cards-v1',(out/'after/index.html').read_bytes())
    self.assertTrue(h.execute(out))
    self.assertEqual(state['version']['config'],config)
    self.assertEqual(sum(isinstance(e[0],str) and '/releases?' in e[0] for e in events),1)
    (out/'after/app.js').write_bytes(b'tampered')
    with self.assertRaises(h.Stop):h.validate(out)
 def test_current_card_prerequisite_and_low_disk_block_before_deploy(self):
  files=baseline_files();files.pop('game/card-catalog.js');buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for f,v in files.items():z.writestr(f,v)
  with self.assertRaisesRegex(R.Stop,'CURRENT_CARD_BACKEND_REQUIRED'):R.patch_archive(buf.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
  import shutil
  with tempfile.TemporaryDirectory() as directory,mock.patch.object(shutil,'disk_usage',return_value=type('Usage',(),{'free':0})()):
   with self.assertRaisesRegex(R.Stop,'DISK_FREE'):R.prepare(Path(directory),Path(directory))
   self.assertEqual(list(Path(directory).iterdir()),[])
if __name__=='__main__':unittest.main()
