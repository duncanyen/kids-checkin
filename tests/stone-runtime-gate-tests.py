import copy,datetime,importlib.util,json,os,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def mod(p,name):s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
m=mod(ROOT/'scripts/prepare-stone-runtime-gate.py','runtime_gate');w=mod(ROOT/'scripts/release-weekly-rankings-20261130.py','metadata_tools')
def bundle():
 js="const C=require('./game-admin/functions/refinement-core.cjs'),R=require('./game-admin/functions/refinement-reset-config.cjs'),S=require('./game-admin/functions/refinement-stone-rewards.cjs');const b={refining:C.defaults(),reset:R.defaults(),stones:S.defaults()};b.refining.levels.forEach(r=>r.enabled=true);Object.values(b).forEach(c=>c.version=process.argv[1]);process.stdout.write(JSON.stringify(b));"
 return json.loads(subprocess.check_output(['node','-e',js,m.VERSION],cwd=ROOT))
def report(b):return {'scopeHash':'7fa69086c9404efcaca14bf3b1e4f26b1e9073a83f7e1435dc6138487547c73e','productionWrites':False,'channels':{k:{'configured':True,'revision':1,'version':m.VERSION,'contentHash':m.digest(v)} for k,v in b.items()},'bundleHash':m.digest(b),'release':{'revision':0,'version':None,'allowlistCount':0,'flags':{k:False for k in m.FLAGS}},'gaps':['RUNTIME_RELEASE_CONTROL_CLOSED_OR_UNKNOWN_SEPARATE_CHANGE_REQUIRED'],'publicStoneFiles':[{'matches':True} for _ in range(5)]}
def row(region='asia-east1',name='gameOpsFarmTransaction',gate='false'):
 env={'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false','CUSTOM_VALUE':'preserve'}
 if gate is not None:env[m.KEY]=gate
 return {'name':w.identity(region,name),'environment':'GEN_2','state':'ACTIVE','buildConfig':{'runtime':'nodejs22','entryPoint':name,'source':{'storageSource':{'bucket':'fixture','object':'original.zip','generation':'1'}}},'serviceConfig':{'environmentVariables':env,'secretEnvironmentVariables':[{'key':'KEEP','version':'1'}],'service':'projects/homebasedb/locations/'+region+'/services/'+name.lower(),'revision':'old','maxInstanceCount':10}}
class Tests(unittest.TestCase):
 def test_exact_published_three_channels_and_approved_business_values(self):
  b=bundle();r=report(b);self.assertEqual(set(m.check_review(r,b)),{'refining','reset','stones'})
  for mutate in [lambda r:r['channels']['stones'].update(version='other'),lambda r:r['channels']['refining'].update(revision=2),lambda r:r['release'].update(allowlistCount=1),lambda r:r['release']['flags'].update(stoneSources=True),lambda r:r['publicStoneFiles'][0].update(matches=False)]:
   x=copy.deepcopy(r);mutate(x)
   with self.assertRaises(m.Stop):m.check_review(x,b)
 def test_business_change_is_not_hidden_by_recomputed_hash(self):
  b=bundle();b['stones']['mission']['min']=2;b['stones']['mission']['max']=2
  with self.assertRaisesRegex(m.Stop,'APPROVED_PREVIEW'):m.check_review(report(b),b)
 def test_target_scope_is_exactly_eight_existing_calls_not_observers_or_announcements(self):
  self.assertEqual(len(m.TARGETS),8);self.assertEqual({n for _,n in m.TARGETS},{'gameOpsAdmin','gameOpsDailyChallenges','gameOpsFarmTransaction','gameOpsRedeem'})
 def test_enabling_one_environment_key_and_conditional_restore_preserve_absence_and_other_values(self):
  for gate in [None,'false']:
   r=row(gate=gate);old=copy.deepcopy(r);enabled=copy.deepcopy(r);enabled['serviceConfig']['environmentVariables']=m.env_for(r['serviceConfig']['environmentVariables'],True);enabled['serviceConfig']['revision']='new';self.assertEqual(m.expected_config(r,True,w),w.stable_config(enabled));self.assertEqual(m.env_for(r['serviceConfig']['environmentVariables'],False),old['serviceConfig']['environmentVariables']);self.assertEqual(r,old)
 def test_source_settings_secrets_and_statistics_are_protected(self):
  a=row();b=copy.deepcopy(a);b['serviceConfig']['secretEnvironmentVariables'][0]['version']='2';self.assertNotEqual(m.expected_config(a,False,w),w.stable_config(b));a['serviceConfig']['environmentVariables']['NEXUS_REFINEMENT_STATISTICS_ENABLED']='true'
  with self.assertRaises(w.Stop):m.validate_target(a,'asia-east1','gameOpsFarmTransaction','false',w)
 def test_settings_guard_only_reads_seven_exact_config_documents_and_rejects_closed_pointer_creation(self):
  b=bundle();r=report(b);docs={'ops_refinement_release/current':None}
  for k,(pointer,prefix) in m.POINTERS.items():docs[pointer]={'schemaVersion':1,'revision':1,'activeVersion':m.VERSION};docs[prefix+m.VERSION]={**b[k],'contentHash':m.digest(b[k])}
  allowed=set(docs)
  class Cloud:
   def __init__(self,paths):assert set(paths)==allowed
   def batch(self,paths):return copy.deepcopy(docs),'fixture-time'
  reader=type('Reader',(),{'MASK':None,'Cloud':Cloud})
  self.assertTrue(m.settings_guard({'bundle':b,'channels':r['channels']},reader));docs['ops_refinement_release/current']={'flags':{k:False for k in m.FLAGS},'allowlist':[]}
  with self.assertRaises(m.Stop):m.settings_guard({'bundle':b,'channels':r['channels']},reader)
 def test_no_write_without_separate_explicit_authorization(self):
  class Cloud:pass
  fakew=type('W',(),{'Cloud':Cloud})
  with tempfile.TemporaryDirectory() as d,patch.object(m,'bindings',return_value=({},None,fakew)),patch.dict(os.environ,{},clear=True):
   args=type('Args',(),{'postcheck':False,'rollback_approved':False})()
   with self.assertRaisesRegex(m.Stop,'SEPARATE_EXPLICIT_RUNTIME_CHANGE_APPROVAL'):m.execute(args,Path(d))
   self.assertEqual(list(Path(d).iterdir()),[])
 def test_every_patch_is_environment_only_and_rollback_never_sends_build_source(self):
  # Actual executor with local fixtures, preserving per-step settings and target checks.
  for rollback in [False,True]:
   rows={w.identity(r,n):row(r,n,'true' if rollback else 'false') for r,n in m.TARGETS};events=[];docs=bundle()
   class Cloud:
    def inventory(self):return copy.deepcopy(rows)
    def hosting(self):return {'version':'admin-unchanged'}
    def describe(self,r,n):return copy.deepcopy(rows[w.identity(r,n)])
    def request(self,url,body,method):
     assert method=='PATCH' and url.endswith('?updateMask=serviceConfig.environmentVariables')
     assert set(body)=={'name','serviceConfig'} and set(body['serviceConfig'])=={'environmentVariables'}
     assert body['serviceConfig']['environmentVariables']['CUSTOM_VALUE']=='preserve'
     assert body['serviceConfig']['environmentVariables'][m.KEY]==('false' if rollback else 'true')
     rows[body['name']]['serviceConfig']['environmentVariables']=body['serviceConfig']['environmentVariables'];rows[body['name']]['serviceConfig']['revision']='new';events.append(body)
     return {'name':'fixture-operation'}
   cloud=Cloud()
   class FW:
    Cloud=lambda:cloud
    identity=staticmethod(w.identity);canonical=staticmethod(w.canonical);stable_config=staticmethod(w.stable_config)
    wait_operation=staticmethod(lambda *a:None)
   with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'result';out.mkdir();targets=[]
    for r,n in m.TARGETS:
     before=row(r,n);m.save(out/(r+'-'+n+'-before.private.json'),before);targets.append({'region':r,'function':n,'metadataHash':m.digest(w.canonical(before))})
    plan={'createdAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'targets':targets,'protected':{},'hosting':{'version':'admin-unchanged'}}
    env={'NEXUS_STONE_RUNTIME_ROLLBACK_APPROVAL':'APPROVE_CONDITIONAL_STONE_RUNTIME_ROLLBACK'} if rollback else {'NEXUS_STONE_RUNTIME_APPROVAL':'APPROVE_PREPARED_STONE_RUNTIME_GATE_ONLY'}
    args=type('Args',(),{'postcheck':False,'rollback_approved':rollback})()
    with patch.object(m,'bindings',return_value=(plan,None,FW)),patch.object(m,'settings_guard',return_value=True),patch.object(m,'verify_target',side_effect=lambda c,x,o,w,e:c.describe(x['region'],x['function'])),patch.object(m,'inspect',return_value={'fixture':True}),patch.object(m.Path,'home',return_value=Path(d)),patch.dict(os.environ,env):m.execute(args,out)
    self.assertEqual(len(events),8);self.assertTrue((out/('rollback-approval.private.json' if rollback else 'execution-approval.private.json')).exists())
 def test_live_source_change_is_rejected_without_any_update(self):
  current=row();old=copy.deepcopy(current)
  class Cloud:
   def describe(self,*args):return current
   def archive(self,*args):return b'changed-source'
  with tempfile.TemporaryDirectory() as d:
   out=Path(d);m.save(out/'asia-east1-gameOpsFarmTransaction-before.private.json',old)
   x={'region':'asia-east1','function':'gameOpsFarmTransaction','sourceManifest':{'index.cjs':'original'}}
   with patch.object(w,'archive_map',return_value={'index.cjs':'changed'}):
    with self.assertRaisesRegex(m.Stop,'FUNCTION_SOURCE_CHANGED'):m.verify_target(Cloud(),x,out,w,False)
 def test_unknown_cli_operation_rejected_without_network(self):
  p=subprocess.run(['python3',str(ROOT/'scripts/prepare-stone-runtime-gate.py'),'--apply'],capture_output=True,text=True);self.assertEqual(p.returncode,2)
if __name__=='__main__':unittest.main()
