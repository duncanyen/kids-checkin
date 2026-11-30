import contextlib,copy,hashlib,importlib.util,io,json,os,subprocess,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,rel):
 spec=importlib.util.spec_from_file_location(name,ROOT/rel);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
T=module('entry_deploy','scripts/deploy-entry-hit-backend.py');W=module('entry_utils','scripts/release-weekly-rankings-20261130.py')
def sources():
 old={k:subprocess.check_output(['git','-C',str(ROOT),'show','36248d75be248bf099474f56ccd1c9d4379f7587:'+v[0]]) for k,v in T.FILES.items()};new={k:(ROOT/v[0]).read_bytes() for k,v in T.FILES.items()};buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w') as z:
  for k,v in old.items():z.writestr(k,v)
  z.writestr('game/ranking-core.js',b'keep current weekly rankings');z.writestr('weapon-instance-config.cjs',b'keep existing defaults');z.writestr('package.json',b'{"name":"unchanged"}')
 return buf.getvalue(),new
class Cases(unittest.TestCase):
 def test_patch_changes_exactly_three_files_and_rejects_unknown_source(self):
  old,new=sources();updated,manifest=T.patch_archive(old,new,W);before=W.archive_map(old)
  self.assertEqual({p for p in before if before[p]!=manifest[p]},set(T.FILES));self.assertEqual(before['game/ranking-core.js'],manifest['game/ranking-core.js']);self.assertEqual(W.archive_map(updated),manifest)
  wrong=dict(new);wrong['farm-combat.cjs']=b'unknown';self.assertRaises(T.Stop,T.patch_archive,old,wrong,W)
  changed=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(old)) as src,zipfile.ZipFile(changed,'w') as dest:
   for entry in src.infolist():dest.writestr(entry,b'unreviewed base' if entry.filename=='farm-combat.cjs' else src.read(entry))
  self.assertRaisesRegex(T.Stop,'CURRENT_SOURCE_BASE',T.patch_archive,changed.getvalue(),new,W)
  with zipfile.ZipFile(io.BytesIO(updated)) as z:self.assertEqual(z.read('weapon-instance-config.cjs'),b'keep existing defaults')
 def row(self,region):
  return {'name':W.identity(region,'gameOpsFarmTransaction'),'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':'gameOpsFarmTransaction','source':{'storageSource':{'bucket':'old','object':'source.zip','generation':'1'}},'environmentVariables':{'GOOGLE_NODE_RUN_SCRIPTS':''}},'serviceConfig':{'revision':'old','service':'projects/homebasedb/locations/'+region+'/services/gameopsfarmtransaction','environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false','KEEP_CUSTOM_VALUE':'same'},'secretEnvironmentVariables':[{'key':'EXISTING_SECRET','version':'latest'}]}}
 def test_target_accepts_existing_open_master_without_mutating_it(self):
  row=self.row('asia-east1');before=copy.deepcopy(row);T.target(row,'asia-east1',W);self.assertEqual(row,before)
  for key,value in [('NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','false'),('NEXUS_REFINEMENT_STATISTICS_ENABLED','true')]:
   bad=copy.deepcopy(row);bad['serviceConfig']['environmentVariables'][key]=value;self.assertRaises(ValueError,T.target,bad,'asia-east1',W)
 def prepared(self,out):
  old,new=sources();updated,manifest=T.patch_archive(old,new,W);(out/'replacement').mkdir()
  for k,data in new.items():p=out/'replacement'/k;p.parent.mkdir(exist_ok=True);p.write_bytes(data)
  targets=[]
  for region,name in T.TARGETS:
   prefix=region+'-'+name;row=self.row(region);(out/(prefix+'-before.zip')).write_bytes(old);(out/(prefix+'-new.zip')).write_bytes(updated);W.save(out/(prefix+'-before.private.json'),row)
   targets.append({'region':region,'function':name,'metadataHash':W.digest(W.canonical(row)),'beforeSha256':T.sha(old),'newSha256':T.sha(updated),'manifest':manifest,'policyHash':'policy'})
  other={'name':'other','state':'ACTIVE'};p={'project':'homebasedb','candidate':T.COMMIT,'toolSha256':T.sha(Path(T.__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':{'other':W.digest(other)},'hosting':{'name':'unchanged'},'main':'player-main'};W.save(out/'plan.private.json',p);(out/'plan.sha256').write_text(W.digest(p));return old,updated,other
 def test_exact_two_source_patches_keep_environment_and_secrets_and_postcheck_is_read_only(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);old,updated,other=self.prepared(out);calls=[];states={};case=self
   class Cloud:
    def describe(self,region,name):
     row=case.row(region)
     if region in states:row['serviceConfig']['revision']='new'
     return row
    def inventory(self):return {**{W.identity(r,n):self.describe(r,n) for r,n in T.TARGETS},'other':other}
    def hosting(self):return {'name':'unchanged'}
    def archive(self,row):return updated if row['serviceConfig']['revision']=='new' else old
    def upload(self,region,data):calls.append(('upload',region));case.assertEqual(data,updated);return {'bucket':'upload','object':'source.zip','generation':'2'}
    def request(self,url,body,method):
     case.assertEqual(method,'PATCH');case.assertTrue(url.endswith('?updateMask=buildConfig.source'));case.assertEqual(set(body),{'name','buildConfig'});case.assertEqual(set(body['buildConfig']),{'source'});region=body['name'].split('/')[3];states[region]=True;calls.append(('PATCH',region));return {'name':'operation'}
   with patch.object(T,'load',return_value=W),patch.object(W,'Cloud',Cloud),patch.object(W,'policy',return_value='policy'),patch.object(W,'wait_operation'),patch.object(T,'main_ref',return_value='player-main'),patch.object(Path,'home',return_value=out),patch.dict(os.environ,{'NEXUS_ENTRY_HIT_BACKEND_APPROVAL':'APPROVE_TWO_EXISTING_FARM_FUNCTIONS_SOURCE_ONLY'}),contextlib.redirect_stdout(io.StringIO()):
    self.assertTrue(T.execute(out));self.assertEqual([r for op,r in calls if op=='PATCH'],['asia-east1','asia-southeast1']);before=list(calls);self.assertTrue(T.execute(out,True));self.assertEqual(calls,before);self.assertRaises(ValueError,T.execute,out);self.assertEqual(calls,before)
 def test_missing_approval_never_uploads_or_patches(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);self.prepared(out)
   with patch.object(T,'load',return_value=W),patch.object(W,'Cloud'),patch.dict(os.environ,{'NEXUS_ENTRY_HIT_BACKEND_APPROVAL':''}):self.assertRaisesRegex(T.Stop,'APPROVAL',T.execute,out)
   self.assertFalse((out/'.nexus-entry-hit-backend-78a3c2c-attempt.json').exists())
if __name__=='__main__':unittest.main()
