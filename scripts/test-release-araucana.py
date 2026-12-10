"""Offline release lifecycle tests; no production credentials or network calls."""
import ast,re,builtins,contextlib,copy,hashlib,importlib.util,io,json,os,subprocess,symtable,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('araucana',ROOT/'scripts/release-araucana.py');R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
class W:
 Stop=R.Stop
 identity=staticmethod(lambda r,n:f'projects/homebasedb/locations/{r}/functions/{n}')
 canonical=staticmethod(copy.deepcopy)
 digest=staticmethod(lambda x:hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest())
 save=staticmethod(lambda p,x:p.write_text(json.dumps(x,sort_keys=True)))
 policy=staticmethod(lambda x:'same-policy')
 closed=staticmethod(lambda *args:None)
 zip_entries=staticmethod(lambda data:(lambda z:(z,z.infolist()))(zipfile.ZipFile(io.BytesIO(data))))
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data))as z:return {n:R.sha(z.read(n))for n in z.namelist()}
def archive_files():
 mapping={'game/poultry.js':'js/farm/poultry.js','game/inventory-core.js':'js/farm/inventory-core.js','game/save-core.js':'js/farm/save-core.js','domain.cjs':'game-admin/functions/domain.cjs'}
 files={p:subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':'+source])for p,source in mapping.items()}
 # Model unrelated source-only releases absent from Git main.
 files['domain.cjs']+=b'\n// newer live card rewards retained\n'
 files.update({'service.cjs':b'// live card adjustments, redeem and playtime','farm-combat.cjs':b'// live completion protocol','game/ranking-core.js':b'// live current contest','admin-player-cards.cjs':b'// live admin card mutation','card-adjustments.cjs':b'// live card grants'})
 return files
def packed(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w')as z:
  for p,v in files.items():z.writestr(p,v)
 return b.getvalue()
def inventory():
 rows={W.identity(r,n):{'name':W.identity(r,n),'serviceConfig':{'environmentVariables':{'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true'}}}for r,n in R.TARGETS}
 rows[W.identity('asia-east1','gameOpsGuardDog')]={'guardDogPreserved':True};return rows
class Checks(unittest.TestCase):
 def test_no_missing_globals_and_fixed_scope(self):
  table=symtable.symtable((ROOT/'scripts/release-araucana.py').read_text(),'release','exec');defined={s.get_name()for s in table.get_symbols()if s.is_assigned()or s.is_imported()or s.is_namespace()}|set(dir(builtins))|{'__file__','__name__'}
  def visit(t):
   for s in t.get_symbols():
    if s.is_global()and s.is_referenced():self.assertIn(s.get_name(),defined,(t.get_name(),s.get_name()))
   for t in t.get_children():visit(t)
  visit(table);self.assertEqual(len(R.TARGETS),8);self.assertEqual(len(R.PLAYER_FILES),15)
  self.assertNotIn('gameOpsGuardDog',{n for r,n in R.TARGETS})
  self.assertEqual(R.SPEC['patches'],json.loads((ROOT/'scripts/araucana-source-patches.json').read_text()))
 def test_pinned_player_files_match_reviewed_feature_commit(self):
  for p,h in R.PLAYER_FILES.items():
   self.assertEqual(R.sha((ROOT/p).read_bytes()),h)
   self.assertEqual(R.sha(subprocess.check_output(['git','-C',str(ROOT),'show',R.COMMIT+':'+p])),h)
 def test_each_archive_changes_only_four_modules_preserving_live_additions(self):
  files=archive_files();data=packed(files)
  for _,name in R.TARGETS:
   result,manifest=R.patch_archive(data,R.SPEC['patches'],W,name)
   with zipfile.ZipFile(io.BytesIO(result))as z:
    self.assertEqual(set(z.namelist()),set(files))
    for p,v in files.items():
     if p not in R.SPEC['patches']:self.assertEqual(z.read(p),v)
    self.assertTrue(z.read('domain.cjs').endswith(b'// newer live card rewards retained\n'))
   self.assertEqual(manifest,W.archive_map(result))
   with self.assertRaises(R.Stop):R.patch_archive(result,R.SPEC['patches'],W,name)
 def test_historical_inventory_and_save_variants_keep_every_existing_key_and_other_code(self):
  versions=['0e2c9f1e48dd1362a6237df36db844ee0da9a1e4','ff1f7931561a48761c3b6289157f32dd80d7d8f3','1613f407073dd3ecfc3334de6b5a18d153813af5']
  for commit in versions:
   files=archive_files()
   for name in ['inventory-core.js','save-core.js']:files['game/'+name]=subprocess.check_output(['git','-C',str(ROOT),'show',commit+':js/farm/'+name])
   result,_=R.patch_archive(packed(files),R.SPEC['patches'],W,'gameOpsRedeem')
   with zipfile.ZipFile(io.BytesIO(result))as z:
    for name,declaration in [('game/inventory-core.js','export const INVENTORY_KEYS'),('game/save-core.js','const counts')]:
     old=files[name].decode();new=z.read(name).decode()
     pattern=re.escape(declaration)+r' = (\[[^\]]+\])'
     oldkeys=ast.literal_eval(re.search(pattern,old)[1]);newkeys=ast.literal_eval(re.search(pattern,new)[1])
     self.assertEqual(newkeys,['araucanaEggs',*oldkeys]);self.assertEqual(len(newkeys),len(set(newkeys)))
    self.assertIn(b'// live card adjustments',z.read('service.cjs'))
    with tempfile.TemporaryDirectory()as directory:
     for name in R.SPEC['patches']:
      target=Path(directory)/Path(name).name;target.write_bytes(z.read(name));subprocess.run(['node','--check',str(target)],capture_output=True,check=True)
 def test_preexisting_new_egg_in_another_position_is_not_added_twice(self):
  files=archive_files();files['game/inventory-core.js']+=b"\n// araucanaEggs already exists in an unreviewed version\n"
  with self.assertRaisesRegex(R.Stop,'ALREADY_PRESENT'):R.patch_archive(packed(files),R.SPEC['patches'],W,'gameOpsRedeem')
 def test_missing_and_unknown_source_fail_closed(self):
  for missing in [True,False]:
   f=archive_files()
   if missing:f.pop('game/save-core.js')
   else:f['game/poultry.js']=b'unknown live source'
   with self.assertRaises(R.Stop):R.patch_archive(packed(f),R.SPEC['patches'],W,'gameOpsAdmin')
 def test_controls_capture_custom_card_and_monster_settings_without_overwriting(self):
  values={'ops_game_config/cards':{'fields':{'selection':{'stringValue':'independent'},'chance':{'integerValue':'1000'}}},'ops_game_config/chests':{'custom':'keep'},'ops_game_config/encounters':{'capybara':'current-custom'}}
  reads=[]
  def read(cloud,url,optional=False):
   key=url.split('/documents/')[1];reads.append(key);return copy.deepcopy(values.get(key,{'unchanged':True}))
  with mock.patch.multiple(R,read_control=read,project_policy=lambda w:'same',rules_evidence=lambda c:'same'):
   before=copy.deepcopy(values);result=R.controls(None,W)
  self.assertEqual(len(reads),8);self.assertEqual(result['documents']['ops_game_config/cards'],values['ops_game_config/cards']);self.assertEqual(values,before)
 def test_preparation_has_zero_cloud_mutations_and_binds_all_archives(self):
  rows=inventory()
  class Cloud:
   def inventory(self):return copy.deepcopy(rows)
   def hosting(self):return {'version':'same'}
   def archive(self,row):return packed(archive_files())
   def upload(self,*args):raise AssertionError('prepare must not upload')
   def request(self,*args):raise AssertionError('prepare must not PATCH')
  with tempfile.TemporaryDirectory()as d,contextlib.redirect_stdout(io.StringIO()):
   out=Path(d);patch={'load':lambda *a:W,'cloud_client':lambda w:Cloud(),'main_ref':lambda w:R.PLAYER_BASE,'controls':lambda *a:{'unchanged':True},'prepare_player':lambda *a:'a'*40}
   with mock.patch.multiple(R,**patch):R.prepare(out,out)
   p=json.loads((out/'plan.private.json').read_text());self.assertEqual(len(p['targets']),8);self.assertEqual(len(list(out.glob('*-new.zip'))),8);self.assertFalse(list(out.rglob('*attempt*')))
   self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'ARAUCANA_PREPARED_NOT_EXECUTED')
 def test_low_disk_stops_before_download(self):
  with tempfile.TemporaryDirectory()as d,mock.patch.object(R.shutil,'disk_usage',return_value=type('Usage',(),{'free':0})()),mock.patch.object(R,'load',side_effect=AssertionError('must not download')):
   with self.assertRaisesRegex(R.Stop,'DISK_FREE'):R.prepare(Path(d),Path(d))
 def test_postcheck_is_read_only_and_requires_all_fifteen_public_hashes(self):
  with tempfile.TemporaryDirectory()as d,contextlib.redirect_stdout(io.StringIO()):
   out=Path(d);p={'publicationCommit':'a'*40}
   for missing in [False,True]:
    artifact=[{'path':f,'matches':True}for f in R.PLAYER_FILES]
    if missing:artifact.pop()
    with mock.patch.multiple(R,backend_checks=lambda *a:([{'verified':True}for _ in R.TARGETS],True,True),main_ref=lambda w:'a'*40,public_check=lambda w:artifact):
     self.assertEqual(R.postcheck(out,p,W,None),not missing)
    report=json.loads((out/'postcheck-summary.json').read_text());self.assertEqual(report['functionsVerified'],8);self.assertFalse(report['playerDataWritesByTool']);self.assertFalse(report['automaticRetry']);self.assertFalse(report['automaticRollback'])
 def test_changed_main_stops_during_preparation(self):
  class C:
   inventory=lambda self:inventory()
   hosting=lambda self:{}
  with tempfile.TemporaryDirectory()as d,mock.patch.multiple(R,load=lambda *a:W,cloud_client=lambda w:C(),main_ref=lambda w:'b'*40,controls=lambda *a:{},prepare_player=lambda *a:(_ for _ in ()).throw(AssertionError('must not prepare player'))):
   with self.assertRaisesRegex(R.Stop,'PLAYER_MAIN_CHANGED'):R.prepare(Path(d),Path(d))
 def lifecycle(self,mode):
  events=[];rows=inventory()
  class Helper(W):
   reserve=staticmethod(lambda p,data:events.append('reserve:'+p.name))
   wait_operation=staticmethod(lambda *a:events.append('wait'))
  class Cloud:
   inventory=lambda self:copy.deepcopy(rows)
   hosting=lambda self:{'version':'same'}
   describe=lambda self,r,n:copy.deepcopy(rows[W.identity(r,n)])
   def upload(self,r,data):events.append('upload');return {'bucket':'source','object':'archive'}
   def request(self,url,data,method):
    assert method=='PATCH' and url.endswith('?updateMask=buildConfig.source')
    events.append('PATCH')
    if mode=='uncertain':raise R.Stop('HTTP_TIMEOUT_POSTCHECK_ONLY')
    return {'name':'operation'}
  with tempfile.TemporaryDirectory()as d:
   out=Path(d);p={'createdAt':time.time(),'main':R.PLAYER_BASE,'protected':R.protected(rows,W),'hosting':{'version':'same'},'controls':{},'targets':[{'region':r,'function':n,'metadataHash':W.digest(rows[W.identity(r,n)]),'policyHash':'same-policy'}for r,n in R.TARGETS]}
   for r,n in R.TARGETS:(out/(r+'-'+n+'-new.zip')).write_bytes(b'new archive')
   def checks(*args):return ([{'verified':mode!='failed-verification'}for _ in R.TARGETS],True,True)
   patches={'bindings':lambda o:(p,Helper),'cloud_client':lambda w:Cloud(),'main_ref':lambda w:R.PLAYER_BASE,'controls':lambda *a:{'changed':True}if mode=='changed-controls'else {},'verify':lambda *a:events.append('verify'),'backend_checks':checks,'publish_player':lambda *a:events.append('publish'),'public_check':lambda w:[{'matches':True}],'postcheck':lambda *a:True}
   with mock.patch.multiple(R,**patches),mock.patch.dict(os.environ,{'NEXUS_ARAUCANA_RELEASE_APPROVAL':'APPROVE_ARAUCANA_EIGHT_FUNCTIONS_THEN_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
    if mode=='success':self.assertTrue(R.execute(out))
    else:
     with self.assertRaises(R.Stop):R.execute(out)
  return events
 def test_all_eight_verified_before_player_publication(self):
  events=self.lifecycle('success');self.assertEqual(events.count('PATCH'),8);self.assertGreater(events.index('publish'),max(i for i,e in enumerate(events)if e=='verify'))
 def test_uncertain_first_update_is_not_retried_or_published(self):
  events=self.lifecycle('uncertain');self.assertEqual(events.count('PATCH'),1);self.assertNotIn('publish',events)
 def test_control_drift_stops_before_mutation(self):
  events=self.lifecycle('changed-controls');self.assertNotIn('upload',events);self.assertNotIn('PATCH',events)
 def test_failed_verification_blocks_player_publication(self):
  events=self.lifecycle('failed-verification');self.assertNotIn('publish',events)
if __name__=='__main__':unittest.main()
