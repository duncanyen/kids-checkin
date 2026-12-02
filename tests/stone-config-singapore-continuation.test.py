"""Offline continuation tests, with no cloud calls or credentials."""
import copy,importlib.util,json,tempfile,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,file):
 spec=importlib.util.spec_from_file_location(name,ROOT/file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
C=module('stone_continuation','scripts/continue-stone-config-singapore.py')
W=module('metadata_helper','scripts/release-weekly-rankings-20261130.py')
class Continuation(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.home=Path(self.temp.name);self.out=self.home/'original'/'result';self.out.mkdir(parents=True)
  self.rows={W.identity(region,name):{'name':W.identity(region,name),'state':'ACTIVE','revision':'new' if region=='asia-east1' else 'old'}for region,name in C.COMPLETED+C.REMAINING}
  targets=[]
  for region,name in C.COMPLETED+C.REMAINING:
   key=region+'-'+name;old={'name':W.identity(region,name),'state':'ACTIVE','revision':'old'};targets.append({'region':region,'function':name,'metadataHash':W.digest(old),'policyHash':'policy'})
   (self.out/(key+'-before.zip')).write_bytes(b'old');(self.out/(key+'-new.zip')).write_bytes(b'new')
   if region=='asia-east1':(self.out/(key+'-attempt.json')).write_text('{}')
  self.plan={'targets':targets,'createdAt':time.time(),'protected':{},'hosting':'hosting','main':'main'}
  (self.home/'.nexus-stone-compat-2155f69-attempt.json').write_text(json.dumps({'output':str(self.out),'planHash':W.digest(self.plan)}))
  self.uploads=[];self.patches=[];self.verified=[]
  def request(url,body,method):
   self.assertEqual(method,'PATCH');self.assertTrue(url.endswith('?updateMask=buildConfig.source'));self.patches.append(body['name']);self.rows[body['name']]['revision']='new';return {'name':'operation'}
  def upload(region,data):self.uploads.append(region);self.assertEqual(data,b'new');return {'bucket':'private','object':'source'}
  self.cloud=SimpleNamespace(inventory=lambda:copy.deepcopy(self.rows),describe=lambda region,name:copy.deepcopy(self.rows[W.identity(region,name)]),hosting=lambda:'hosting',archive=lambda row:row['revision'].encode(),upload=upload,request=request)
  def verify(cloud,x,out,w):
   self.verified.append(C.identity(x))
   if cloud.describe(*C.identity(x))['revision']!='new':raise C.Stop('NOT_VERIFIED')
  self.r=SimpleNamespace(protected=lambda rows,w:{},main_ref=lambda w:'main',target=lambda row,*args:row,verify=verify,postcheck=lambda *args:True)
  self.w=SimpleNamespace(identity=W.identity,digest=W.digest,canonical=lambda row:row,policy=lambda row:'policy',archive_map=lambda data:data,reserve=W.reserve,save=W.save,wait_operation=lambda *args:None)
 def run_scope(self,execute=False):
  with patch.object(C.Path,'home',return_value=self.home),patch.dict('os.environ',{'NEXUS_STONE_SINGAPORE_CONTINUATION':'CONTINUE_ONLY_TWO_NEVER_SUBMITTED_SINGAPORE_FUNCTIONS'}):
   return (C.execute if execute else C.inspect)(self.out,self.plan,self.r,self.w,self.cloud)
 def test_review_is_read_only_and_execute_patches_only_two_singapore_functions_once(self):
  self.run_scope();self.assertFalse(self.uploads);self.assertFalse(self.patches)
  self.assertTrue(self.run_scope(True));self.assertEqual(self.patches,[W.identity(*x) for x in C.REMAINING]);self.assertEqual(self.uploads,['asia-southeast1']*2)
  with self.assertRaisesRegex(C.Stop,'CONTINUATION_ALREADY_ATTEMPTED'):self.run_scope(True)
  self.assertEqual(len(self.patches),2)
 def test_previously_attempted_singapore_must_not_be_resubmitted(self):
  for suffix in ('attempt','operation.private'):
   p=self.out/('asia-southeast1-gameOpsAdmin-'+suffix+'.json');p.write_text('{}')
   with self.assertRaisesRegex(C.Stop,'ALREADY_ATTEMPTED'):self.run_scope(True)
   p.unlink()
  self.assertFalse(self.uploads);self.assertFalse(self.patches)
 def test_changed_singapore_baseline_or_unverified_taiwan_blocks_all_writes(self):
  key=W.identity(*C.REMAINING[0]);self.rows[key]['revision']='unknown'
  with self.assertRaisesRegex(C.Stop,'SINGAPORE_BASELINE_CHANGED'):self.run_scope(True)
  self.rows[key]['revision']='old';self.rows[W.identity(*C.COMPLETED[0])]['revision']='old'
  with self.assertRaisesRegex(C.Stop,'NOT_VERIFIED'):self.run_scope(True)
  self.assertFalse(self.uploads);self.assertFalse(self.patches)
 def test_global_attempt_plan_binding_and_original_expiry_enforced(self):
  path=self.home/'.nexus-stone-compat-2155f69-attempt.json';prior=path.read_bytes();path.write_text('{}')
  with self.assertRaisesRegex(C.Stop,'NOT_BOUND'):self.run_scope(True)
  path.write_bytes(prior);self.plan['createdAt']=time.time()-86401
  with self.assertRaisesRegex(C.Stop,'EXPIRED'):self.run_scope(True)
  self.assertFalse(self.uploads)
 def test_original_tool_pin_and_protected_services_enforced(self):
  self.assertEqual(C.hashlib.sha256((ROOT/'scripts/deploy-stone-config-compat.py').read_bytes()).hexdigest(),C.ORIGINAL_SHA)
  self.cloud.hosting=lambda:'changed'
  with self.assertRaisesRegex(C.Stop,'PROTECTED_BASELINE_CHANGED'):self.run_scope(True)
  self.assertFalse(self.uploads);self.assertFalse(self.patches)
 def test_interrupted_patch_cannot_be_replayed(self):
  self.cloud.request=lambda *a,**k:(_ for _ in ()).throw(KeyboardInterrupt())
  with self.assertRaises(KeyboardInterrupt):self.run_scope(True)
  with self.assertRaisesRegex(C.Stop,'CONTINUATION_ALREADY_ATTEMPTED'):self.run_scope(True)
  self.assertEqual(len(self.uploads),1)
if __name__=='__main__':unittest.main()
