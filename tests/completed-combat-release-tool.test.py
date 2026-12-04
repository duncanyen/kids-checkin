import copy, hashlib, importlib.util, io, json, os, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
M=module('completed_release',ROOT/'scripts/release-completed-combat.py')
W=module('completion_metadata',ROOT/'scripts/release-weekly-rankings-20261130.py')
class Reply(io.BytesIO):
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
class ReleaseTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.out=self.root/'proof';self.out.mkdir();self.remote=M.PLAYER_BASE;self.patches=[];self.pushes=[];self.lose=False;self.pending=False
  self.old={name:subprocess.check_output(['git','-C',str(ROOT),'show','c31ebb2:'+value[0]]) for name,value in M.FILES.items()}
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   for n,data in self.old.items():z.writestr(n,data)
   z.writestr('untouched.cjs',b'unchanged runtime')
  self.original=buf.getvalue();self.zips={r:self.original for r,_ in M.TARGETS};self.uploads={}
  self.rows={W.identity(r,n):{'name':W.identity(r,n),'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':n,'source':{'storageSource':{'bucket':'before','object':r,'generation':'1'}}},'serviceConfig':{'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'},'allTrafficOnLatestRevision':True,'revision':'before'}} for r,n in M.TARGETS}
  owner=self
  class Cloud:
   def inventory(s):return copy.deepcopy(owner.rows)
   def describe(s,r,n):return copy.deepcopy(owner.rows[W.identity(r,n)])
   def hosting(s):return{'version':'untouched-hosting'}
   def archive(s,row):return owner.zips[row['name'].split('/')[3]]
   def upload(s,r,data):owner.uploads[r]=data;return{'bucket':'after','object':r,'generation':'2'}
   def request(s,url,body=None,method=None,binary=False):
    if method!='PATCH':raise AssertionError('Only fixed PATCH expected in mock')
    identity=body['name'];r=identity.split('/')[3];owner.patches.append(identity)
    owner.zips[r]=owner.uploads[r];owner.rows[identity]['buildConfig']['source']=body['buildConfig']['source'];owner.rows[identity]['serviceConfig']['revision']='after'
    if owner.lose:owner.lose=False;owner.rows[identity]['state']='UPDATING' if owner.pending else 'ACTIVE';raise M.Stop('SIMULATED_UNKNOWN_PATCH_REPLY')
    return{'name':f'projects/homebasedb/locations/{r}/operations/test','done':True}
  self.cloud=Cloud()
  old_git=W.git
  def git(repo,*args,**kwargs):
   if args[0]=='fetch':return''
   if args[0]=='push':
    self.pushes.append(args);self.remote=args[-1].split(':')[0];return''
   return old_git(repo,*args,**kwargs)
  class Opener:
   def open(s,req,timeout=0):
    url=req if isinstance(req,str) else req.full_url
    rel=url.split(M.COMMIT+'/')[1];return Reply((ROOT/rel).read_bytes())
  self.stack=[]
  for ctx in [patch.object(M,'load',return_value=W),patch.object(M,'fresh_cloud',return_value=self.cloud),patch.object(M,'release_settings',return_value={'unchanged':'config'}),patch.object(M,'main_ref',side_effect=lambda w:self.remote),patch.object(W,'policy',return_value='same-iam'),patch.object(W,'git',side_effect=git),patch.object(W,'wait_operation'),patch.object(M.urllib.request,'build_opener',return_value=Opener()),patch.object(M.Path,'home',return_value=self.root),patch.object(M,'public_check',return_value=[{'path':p,'matches':True} for p in M.PLAYER_FILES]),patch.dict(os.environ,{'NEXUS_COMBAT_COMPLETION_APPROVAL':'APPROVE_TWO_FARM_FUNCTIONS_THEN_PLAYER_COMPLETION'})]:
   ctx.start();self.stack.append(ctx)
 def tearDown(self):
  for ctx in reversed(self.stack):ctx.stop()
  self.temp.cleanup()
 def prepare(self):M.prepare(self.out,ROOT)
 def test_exact_three_backend_files_and_five_player_files_then_publish_only_after_both_verify(self):
  self.prepare();p,w=M.bindings(self.out);M.execute(self.out)
  self.assertEqual(len(self.patches),2);self.assertEqual(len(self.pushes),1);self.assertEqual(self.remote,p['publicationCommit'])
  for data in self.zips.values():
   with zipfile.ZipFile(io.BytesIO(data)) as z:self.assertEqual(z.read('untouched.cjs'),b'unchanged runtime')
  changed=W.git(ROOT,'diff','--name-only',M.PLAYER_BASE,p['publicationCommit']).splitlines();self.assertEqual(sorted(changed),sorted(M.PLAYER_FILES))
  rb=W.run(['git','-C',str(ROOT),'show',p['rollbackCommit']+':js/farm/battle-page-client.js']).decode();self.assertIn('battlePageId: id,completionProtocol:0,',rb);self.assertIn('async function complete(row)',rb)
  M.execute(self.out,postcheck_only=True);self.assertEqual(len(self.patches),2)
 def test_unknown_first_patch_never_resubmits_it_and_only_continues_never_attempted_second_target(self):
  self.prepare();self.lose=True
  with self.assertRaisesRegex(M.Stop,'UNKNOWN_PATCH'):M.execute(self.out)
  self.assertEqual(len(self.pushes),0);self.assertFalse(M.execute(self.out,postcheck_only=True));self.assertEqual(len(self.patches),1)
  M.execute(self.out,continue_unsubmitted=True);self.assertEqual(len(self.patches),2);self.assertEqual(len(set(self.patches)),2);self.assertEqual(len(self.pushes),1)
 def test_unknown_still_updating_stops_continuation_without_second_patch_or_frontend_push(self):
  self.prepare();self.lose=True;self.pending=True
  with self.assertRaises(M.Stop):M.execute(self.out)
  with self.assertRaises((M.Stop,W.Stop)):M.execute(self.out,continue_unsubmitted=True)
  self.assertEqual(len(self.patches),1);self.assertFalse(self.pushes)
 def test_tampered_source_or_stale_main_cannot_publish(self):
  self.prepare();p,w=M.bindings(self.out);(self.out/'replacement/farm-combat.cjs').write_text('tamper')
  with self.assertRaises(M.Stop):M.execute(self.out)
  self.assertFalse(self.patches);self.assertFalse(self.pushes)
 def test_main_changed_never_overwrites_remote(self):
  self.prepare();self.remote='f'*40
  with self.assertRaisesRegex(M.Stop,'MAIN_CHANGED'):M.execute(self.out)
  self.assertFalse(self.patches);self.assertFalse(self.pushes)
 def test_prepare_rejects_unreviewed_deployed_source_before_mutation(self):
  self.zips['asia-southeast1']=b'not a zip'
  with self.assertRaises(Exception):self.prepare()
  self.assertFalse(self.patches);self.assertFalse(self.pushes)
if __name__=='__main__':unittest.main()
