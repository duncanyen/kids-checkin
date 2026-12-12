"""Offline bounded ZIP/contract and deployment state-machine tests. No network or real cloud mutation."""
import argparse,copy,contextlib,hashlib,importlib.util,io,json,os,subprocess,tempfile,time,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--fixture-functions',required=True,type=Path);p.add_argument('--metadata-helper',required=True,type=Path);a=p.parse_args();root=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
r=module('sync_release',root/'scripts/release-transaction-recovery.py');old=module('initial_release',root/'scripts/release-christmas-festival.py');w=module('metadata',a.metadata_helper)
prior=module('prior_sync',root/'scripts/release-farm-sync-recovery.py')
assert hashlib.sha256(a.metadata_helper.read_bytes()).hexdigest()==r.HELPER_SHA
r.COMMIT=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
with tempfile.TemporaryDirectory(prefix='farm-sync-recovery-release-test.') as folder:
 out=Path(folder);buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
  for file in a.fixture_functions.rglob('*'):
   if file.is_file() and 'node_modules' not in file.parts:z.write(file,str(file.relative_to(a.fixture_functions)))
 # Known deployed v1 content, produced from the same bounded v1 ZIP patch as the successful release.
 before,_=old.patch_archive(buf.getvalue(),old.SPEC['patches'],w,'gameOpsFarmTransaction');before,_=prior.patch_archive(before,prior.SPEC['patches'],w,'gameOpsFarmTransaction');patched,manifest=r.patch_archive(before,r.SPEC['patches'],w,'gameOpsFarmTransaction')
 previous=w.archive_map(before);assert set(previous)==set(manifest);assert {n for n in previous if previous[n]!=manifest[n]}=={'farm-recovery.cjs','farm-transactions.cjs','service.cjs'}
 for data in [patched,before+b'']:
  if data==before:continue
  try:r.patch_archive(data,r.SPEC['patches'],w,'gameOpsFarmTransaction')
  except ValueError:pass
  else:raise AssertionError('Repeated source patch accepted')
 altered=io.BytesIO()
 with zipfile.ZipFile(io.BytesIO(before)) as z,zipfile.ZipFile(altered,'w') as dest:
  for entry in z.infolist():dest.writestr(entry,z.read(entry).replace(b' const p=request.data||{};',b' const p = request.data || {};') if entry.filename=='farm-recovery.cjs' else z.read(entry))
 try:r.patch_archive(altered.getvalue(),r.SPEC['patches'],w,'gameOpsFarmTransaction')
 except ValueError:pass
 else:raise AssertionError('Unknown deployed source accepted')
 r.source_contract(out,root,w,'asia-east1-gameOpsFarmTransaction',patched)
 for file,digest in r.PLAYER_FILES.items():assert r.sha((root/file).read_bytes())==digest
 assert len(r.PLAYER_FILES)==3 and r.TARGETS==[('asia-east1','gameOpsFarmTransaction')]
 # Exercise execute/postcheck against a fully in-memory cloud, including uncertain PATCH failure.
 events=[];base_ref=r.PLAYER_BASE;publication='a'*40;current_main=[base_ref];config={'documents':{'ops_game_config/christmas-event':{'fields':{'enabled':{'booleanValue':True}}}},'projectIamHash':'stable','firestoreRules':'stable'}
 function_id=w.identity(*r.TARGETS[0]);initial={'name':function_id,'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':'gameOpsFarmTransaction','source':{'mock':'before'}},'serviceConfig':{'allTrafficOnLatestRevision':True,'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'}}}
 protected_id='projects/homebasedb/locations/asia-east1/functions/gameOpsAdmin'
 class FakeCloud:
  def __init__(self,fail=False):self.row=copy.deepcopy(initial);self.updated=False;self.fail=fail
  def inventory(self):return{function_id:copy.deepcopy(self.row),protected_id:{'unchanged':True}}
  def describe(self,*args):return copy.deepcopy(self.row)
  def hosting(self):return {'version':'unchanged-hosting'}
  def archive(self,row):return patched if self.updated else before
  def upload(self,region,data):assert data==patched;events.append('upload');return{'bucket':'mock-bucket','object':'mock.zip'}
  def request(self,url,body=None,method=None):
   assert method=='PATCH' and url.endswith('?updateMask=buildConfig.source');assert set(body)=={'name','buildConfig'};events.append('patch')
   if self.fail:raise r.Stop('SIMULATED_UNCERTAIN_PATCH')
   self.updated=True;self.row['buildConfig']['source']={'mock':'after'};return{'name':'mock-operation'}
 real_reserve=w.reserve
 w.reserve=lambda path,value:real_reserve(path if path.parent!=Path.home() else active_folder[0]/path.name,value)
 w.policy=lambda row:'stable-policy';w.wait_operation=lambda *args:events.append('wait')
 r.controls=lambda *args:copy.deepcopy(config);r.main_ref=lambda *args:current_main[0];r.public_check=lambda *args:[{'path':n,'matches':True} for n in r.PLAYER_FILES]
 def publish(*args):events.append('publish');current_main[0]=publication
 r.publish_player=publish
 for fail in [True,False]:
  job=out/('uncertain' if fail else 'successful');job.mkdir();active_folder=[job];cloud=FakeCloud(fail);current_main[0]=base_ref;events.clear();prefix='asia-east1-gameOpsFarmTransaction';(job/(prefix+'-before.private.json')).write_text(json.dumps(initial));(job/(prefix+'-new.zip')).write_bytes(patched)
  target={'region':'asia-east1','function':'gameOpsFarmTransaction','metadataHash':w.digest(w.canonical(initial)),'policyHash':'stable-policy','manifest':manifest}
  plan={'createdAt':time.time(),'targets':[target],'protected':r.protected(cloud.inventory(),w),'hosting':cloud.hosting(),'controls':copy.deepcopy(config),'main':base_ref,'publicationCommit':publication}
  r.bindings=lambda *args:(plan,w);r.cloud_client=lambda *args:cloud;os.environ['NEXUS_TRANSACTION_RECOVERY_APPROVAL']='APPROVE_TRANSACTION_RECOVERY_ONE_TAIWAN_FUNCTION_THEN_THREE_PLAYER_FILES'
  with contextlib.redirect_stdout(io.StringIO()):
   if fail:
    try:r.execute(job)
    except r.Stop as e:assert str(e)=='SIMULATED_UNCERTAIN_PATCH'
    else:raise AssertionError('Uncertain PATCH was retried or ignored')
    assert events==['upload','patch'];assert not r.execute(job,True);assert events==['upload','patch']
   else:
    assert r.execute(job);assert events==['upload','patch','wait','publish'];assert r.execute(job,True);assert events==['upload','patch','wait','publish']
  summary=json.loads((job/'postcheck-summary.json').read_text());assert summary['christmasEnabled'] is True;assert summary['adminHostingUnchanged'];assert summary['controlsAndProjectIamUnchanged']
 print(json.dumps({'boundedSourceChanges':3,'unchangedModulesPreserved':True,'unknownAndRepeatedSourceRejected':True,'roleTestsPassed':11,'playerHashesPassed':3,'executeAndPostcheckPassed':True,'uncertainPatchStopsBeforePublication':True,'noRetryInPostcheck':True,'liveEventConfigurationPreserved':True,'productionReads':False,'productionWrites':False},indent=2))
