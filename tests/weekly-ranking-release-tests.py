import copy, importlib.util, io, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('weekly_release',ROOT/'scripts/release-weekly-rankings-20261130.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
OLD=m.run(['git','-C',str(ROOT),'show',m.BASE+':js/farm/ranking-core.js'])
NEW=(ROOT/'js/farm/ranking-core.js').read_bytes()
FLAGS=['weaponInstanceEnabled','weaponRefinementEnabled','refinementResetEnabled','refinementCombatBonusEnabled','refinementStoneRewardEnabled','refinementReleaseControlEnabled']
def archive(extra=None,ranking=OLD):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for k,v in {'index.cjs':b'// unchanged entry point','package.json':b'{"engines":{"node":"22"}}','game/ranking-core.js':ranking,'weapon-instance-config.cjs':('\n'.join('const '+x+'=false;' for x in FLAGS)).encode(),**(extra or {})}.items():z.writestr(k,v)
 return b.getvalue()
def function(name='gameOpsFarmTransaction',region='asia-east1'):
 return {'name':m.identity(region,name),'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':name,'environmentVariables':{'GOOGLE_NODE_RUN_SCRIPTS':''}},'serviceConfig':{'revision':'old','serviceAccountEmail':'fixture@local','secretEnvironmentVariables':[{'key':'KEEP','version':'1'}],'environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'false','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false'}}}
class Tests(unittest.TestCase):
 def test_exact_source_only_patch_preserves_every_other_file(self):
  old=archive({'private-setting.cjs':b'preserve this configuration'});new,manifest=m.patch_archive(old,NEW,'gameOpsFarmTransaction');a=m.archive_map(old);b=m.archive_map(new)
  self.assertEqual([k for k in a if a[k]!=b[k]],['game/ranking-core.js']);self.assertEqual(b['game/ranking-core.js'],m.NEW['js/farm/ranking-core.js']);self.assertEqual(b,manifest)
 def test_wrong_deployed_period_and_unsafe_archives_stop(self):
  for a in [archive(ranking=b'unknown period'),archive({'../outside':b'bad'}),archive({'/absolute':b'bad'})]:
   with self.assertRaises(m.Stop):m.patch_archive(a,NEW,'gameOpsFarmTransaction')
 def test_open_feature_source_and_runtime_stop(self):
  with self.assertRaises(m.Stop):m.patch_archive(archive({'weapon-instance-config.cjs':b'const weaponInstanceEnabled=true;'}),NEW,'gameOpsFarmTransaction')
  for key in ['NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED','NEXUS_REFINEMENT_STATISTICS_ENABLED']:
   row=function();row['serviceConfig']['environmentVariables'][key]='true'
   with self.assertRaises(m.Stop):m.closed(row,'gameOpsFarmTransaction','asia-east1')
 def test_older_readonly_announcement_source_can_omit_later_feature_definitions(self):
  old=archive({'weapon-instance-config.cjs':b'const weaponInstanceEnabled=false;'});new,_=m.patch_archive(old,NEW,'gameOpsAnnouncements');self.assertEqual(m.archive_map(new)['game/ranking-core.js'],m.NEW['js/farm/ranking-core.js'])
  with self.assertRaises(m.Stop):m.patch_archive(old,NEW,'gameOpsFarmTransaction')
 def test_runtime_identity_and_existing_parameters_must_match(self):
  for mutate in [lambda r:r.update(state='DEPLOYING'),lambda r:r.update(name='projects/other/locations/asia-east1/functions/gameOpsFarmTransaction'),lambda r:r['buildConfig'].update(runtime='nodejs20')]:
   row=function();mutate(row)
   with self.assertRaises(m.Stop):m.closed(row,'gameOpsFarmTransaction','asia-east1')
  row=function('gameOpsAnnouncements');row['serviceConfig']['environmentVariables'].pop('NEXUS_FARM_BACKEND_ENABLED');self.assertEqual(m.closed(row,'gameOpsAnnouncements','asia-east1'),row)
 def test_source_revision_changes_do_not_hide_env_secrets_or_resource_changes(self):
  a=function();b=copy.deepcopy(a);b['serviceConfig']['revision']='new';b['buildConfig']['source']={'storageSource':{'bucket':'b','object':'o'}};self.assertEqual(m.stable_config(a),m.stable_config(b))
  b['serviceConfig']['secretEnvironmentVariables'][0]['version']='2';self.assertNotEqual(m.stable_config(a),m.stable_config(b))
 def test_target_allowlist_and_protected_inventory(self):
  a={m.identity(*x):function(x[1],x[0]) for x in m.TARGETS};a[m.identity('asia-east1','gameOpsAdmin')]=function('gameOpsAdmin');self.assertEqual(set(m.protected(a)),{m.identity('asia-east1','gameOpsAdmin')});self.assertEqual(len(m.TARGETS),4);self.assertEqual(m.FIELDS,['farm.stolenEggs20261130','farm.monsterKills20261130'])
 def test_alternate_index_actual_git_commit_has_exactly_two_files_without_changing_checkout(self):
  real=m.git;before=real(ROOT,'status','--porcelain');head=real(ROOT,'rev-parse','HEAD')
  def local_git(repo,*args,**kw):return '' if args[0]=='fetch' else real(repo,*args,**kw)
  with tempfile.TemporaryDirectory() as d,patch.object(m,'remote_main',return_value=m.BASE),patch.object(m,'git',side_effect=local_git):
   commit=m.prepare_player(ROOT,Path(d));self.assertEqual(real(ROOT,'rev-parse',commit+'^'),m.BASE);self.assertEqual(sorted(real(ROOT,'diff','--name-only',m.BASE,commit).splitlines()),sorted(m.NEW))
   for f,h in m.NEW.items():self.assertEqual(m.sha(m.run(['git','-C',str(ROOT),'show',commit+':'+f])),h)
  self.assertEqual(real(ROOT,'status','--porcelain'),before);self.assertEqual(real(ROOT,'rev-parse','HEAD'),head)
 def test_index_failure_prevents_function_updates_and_main_push(self):
  class Args:postcheck=False
  class Cloud:
   def inventory(self):return {}
   def hosting(self):return {'name':'unchanged'}
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'result';out.mkdir();p={'protected':{},'hosting':{'name':'unchanged'},'repo':str(ROOT),'targets':[],'publicationCommit':'candidate'}
   with patch.object(m,'bindings',return_value=p),patch.object(m,'Cloud',Cloud),patch.object(m,'remote_main',return_value=m.BASE),patch.object(m.Path,'home',return_value=Path(d)),patch.object(m,'indexes',return_value=False),patch.object(m,'run',side_effect=AssertionError('no mutation or push allowed')):
    with self.assertRaisesRegex(m.Stop,'INDEX_SUBMISSION_FAILED'):m.execute(Args(),out)
   self.assertTrue((Path(d)/'.nexus-weekly-rankings-20261130-attempt.json').exists());self.assertFalse((out/'player-push-attempt.json').exists())
 def test_approved_sequence_changes_only_four_function_sources_then_pushes_two_files(self):
  class Args:postcheck=False
  rows={m.identity(*x):function(x[1],x[0]) for x in m.TARGETS};patched,manifest=m.patch_archive(archive(),NEW,'gameOpsFarmTransaction');events=[];published=[False]
  class Cloud:
   def inventory(self):return copy.deepcopy(rows)
   def hosting(self):return {'name':'admin-unchanged'}
   def describe(self,r,n):return copy.deepcopy(rows[m.identity(r,n)])
   def archive(self,row):return patched if row['serviceConfig']['revision']=='new' else archive()
   def upload(self,r,data):self.assert_data=data;events.append(('upload',r));return {'bucket':'fixture','object':'upload.zip'}
   def request(self,url,body=None,method=None):
    if '/operations/' in url:return {'done':True}
    assert method=='PATCH' and url.endswith('?updateMask=buildConfig.source')
    assert set(body)=={'name','buildConfig'} and set(body['buildConfig'])=={'source'}
    row=rows[body['name']];row['buildConfig']['source']=body['buildConfig']['source'];row['serviceConfig']['revision']='new';events.append(('patch',body['name']))
    region=body['name'].split('/')[3];return {'name':'projects/homebasedb/locations/'+region+'/operations/test'}
  cloud=Cloud()
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'result';out.mkdir();targets=[]
   for r,n in m.TARGETS:
    old=rows[m.identity(r,n)];targets.append({'region':r,'function':n,'metadataHash':m.digest(m.canonical(old)),'policyHash':'unchanged','contentManifest':manifest});m.save(out/(r+'-'+n+'-before.private.json'),old);(out/(r+'-'+n+'-new.zip')).write_bytes(patched)
   p={'targets':targets,'protected':{},'hosting':{'name':'admin-unchanged'},'repo':str(ROOT),'publicationCommit':'two-file-commit','toolSha256':'fixture'}
   def local_git(repo,*args,**kw):return m.BASE if args[0]=='rev-parse' else '\n'.join(sorted(m.NEW))
   def local_run(args,**kw):
    if 'push' in args:assert sum(e[0]=='patch' for e in events)==4;published[0]=True;events.append(('push',));return b''
    if 'show' in args:return (ROOT/args[-1].split(':',1)[1]).read_bytes()
    raise AssertionError('unexpected subprocess')
   with patch.object(m,'bindings',return_value=p),patch.object(m,'Cloud',return_value=cloud),patch.object(m,'policy',return_value='unchanged'),patch.object(m,'remote_main',side_effect=lambda repo:'two-file-commit' if published[0] else m.BASE),patch.object(m.Path,'home',return_value=Path(d)),patch.object(m,'indexes',return_value=True),patch.object(m,'git',side_effect=local_git),patch.object(m,'run',side_effect=local_run),patch.object(m,'public_check',return_value=True):m.execute(Args(),out)
   report=json.loads((out/'postcheck-summary.json').read_text());self.assertEqual(report['status'],'RELEASE_VERIFIED');self.assertEqual(sum(e[0]=='patch' for e in events),4);self.assertEqual(sum(e[0]=='push' for e in events),1)
 def test_durable_marker_cannot_be_overwritten(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'marker';m.reserve(p,{'once':1})
   with self.assertRaises(FileExistsError):m.reserve(p,{'twice':2})
   self.assertEqual(json.loads(p.read_text()),{'once':1})
if __name__=='__main__':unittest.main()
