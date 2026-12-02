"""Offline guards only. No credentials, cloud calls, deploys or pushes."""
from unittest.mock import patch
import copy, hashlib, importlib.util, io, json, subprocess, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
R=module('raven_release',ROOT/'scripts/release-raven-king.py')
W=module('release_helper',ROOT/'scripts/release-weekly-rankings-20261130.py')
class ReleaseGuards(unittest.TestCase):
 def setUp(self):
  self.before={name:subprocess.check_output(['git','show',R.COMMIT+'^:'+source],cwd=ROOT) for name,(source,old,new) in R.FILES.items() if old is not None}
  self.before['unchanged.cjs']=b'production source and parameters stay untouched'
  self.new={name:(ROOT/source).read_bytes() for name,(source,old,new) in R.FILES.items()}
 def archive(self,files):
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w')as z:
   for name,data in files.items():z.writestr(name,data)
  return buf.getvalue()
 def test_exact_function_scopes_and_new_module(self):
  for function in ['gameOpsFarmTransaction','gameOpsAdmin']:
   out,manifest=R.patch_archive(self.archive(self.before),self.new,W,function)
   allowed=set(R.FILES) if function=='gameOpsFarmTransaction' else R.ADMIN_FILES
   with zipfile.ZipFile(io.BytesIO(out))as z:
    for name in self.before:self.assertEqual(z.read(name),self.new[name] if name in allowed else self.before[name])
    self.assertEqual('game/raven-core.js'in z.namelist(),function=='gameOpsFarmTransaction')
 def test_archive_rebuild_is_byte_identical_across_wall_clock_times(self):
  old=self.archive(self.before)
  for function in ['gameOpsFarmTransaction','gameOpsAdmin']:
   with patch('zipfile.time.localtime',return_value=(2026,12,2,1,0,0,2,336,0)):
    first,manifest=R.patch_archive(old,self.new,W,function)
   with patch('zipfile.time.localtime',return_value=(2026,12,3,23,59,58,3,337,0)):
    rebuilt,repeated=R.patch_archive(old,self.new,W,function)
   self.assertEqual(first,rebuilt)
   self.assertEqual(manifest,repeated)
 def test_saved_plan_bindings_across_time_and_tampering(self):
  with tempfile.TemporaryDirectory()as temp:
   out=Path(temp);targets=[];old=self.archive(self.before)
   for name,data in self.new.items():
    path=out/'replacement'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
   for region,function in R.TARGETS:
    prefix=region+'-'+function
    with patch('zipfile.time.localtime',return_value=(2026,12,2,1,0,0,2,336,0)):
     new,manifest=R.patch_archive(old,self.new,W,function)
    (out/(prefix+'-before.zip')).write_bytes(old);(out/(prefix+'-new.zip')).write_bytes(new)
    (out/(prefix+'-before.private.json')).write_text('{}')
    targets.append({'region':region,'function':function,'beforeSha256':R.sha(old),'newSha256':R.sha(new),'manifest':manifest,'metadataHash':W.digest(W.canonical({}))})
   plan={'project':R.PROJECT,'candidate':R.COMMIT,'main':R.PLAYER_BASE,'publicationCommit':'a'*40,'toolSha256':R.sha(Path(R.__file__).read_bytes()),'targets':targets}
   (out/'plan.private.json').write_text(json.dumps(plan));(out/'plan.sha256').write_text(W.digest(plan))
   with patch.object(R,'load',return_value=W),patch.object(R,'validate_player'),patch('zipfile.time.localtime',return_value=(2026,12,3,23,59,58,3,337,0)):
    self.assertEqual(R.bindings(out)[0],plan)
    path=out/(R.TARGETS[0][0]+'-'+R.TARGETS[0][1]+'-new.zip')
    path.write_bytes(path.read_bytes()+b'tampered')
    with self.assertRaisesRegex(R.Stop,'PRIVATE_BASELINE_CHANGED'):R.bindings(out)
 def test_unknown_source_or_duplicate_new_module_cannot_be_replaced(self):
  before={**self.before,'farm-combat.cjs':b'an unreviewed production change'}
  with self.assertRaisesRegex(R.Stop,'CURRENT_SOURCE'):R.patch_archive(self.archive(before),self.new,W,'gameOpsFarmTransaction')
  with self.assertRaisesRegex(R.Stop,'ALREADY_EXISTS'):R.patch_archive(self.archive({**self.before,'game/raven-core.js':b'already here'}),self.new,W,'gameOpsFarmTransaction')
  with self.assertRaisesRegex(R.Stop,'HASH_MISMATCH'):R.patch_archive(self.archive(self.before),{**self.new,'farm-combat.cjs':b'changed replacement'},W,'gameOpsFarmTransaction')
 def test_fixed_artifact_manifest_and_additive_scope(self):
  self.assertEqual(R.HELPER_SHA,hashlib.sha256((ROOT/'scripts/release-weekly-rankings-20261130.py').read_bytes()).hexdigest())
  self.assertEqual(len(R.TARGETS),4)
  for name,digest in R.PLAYER_FILES.items():self.assertEqual(hashlib.sha256(subprocess.check_output(['git','show',R.PLAYER_COMMIT+':'+name],cwd=ROOT)).hexdigest(),digest)
 def test_changed_main_stops_before_any_cloud_access_or_publication(self):
  with tempfile.TemporaryDirectory()as temp:
   out=Path(temp)/'evidence';out.mkdir()
   with patch.object(R,'load',return_value=W),patch.object(R,'main_ref',return_value='moved-main'),patch.object(W,'Cloud',side_effect=AssertionError('no cloud calls allowed')),patch.object(R,'prepare_player',side_effect=AssertionError('no player preparation allowed')):
    with self.assertRaisesRegex(R.Stop,'PLAYER_MAIN_CHANGED'):R.prepare(out,ROOT)
   self.assertEqual(list(out.iterdir()),[])
 def test_player_commit_uses_current_main_parent_only_selected_files(self):
  with tempfile.TemporaryDirectory()as temp:
   repo=Path(temp)/'repo';subprocess.run(['git','clone','--shared','--quiet',str(ROOT),str(repo)],check=True);out=Path(temp)/'evidence';out.mkdir()
   git=W.git
   def local_git(repo,*args,**kwargs):return '' if args and args[0]=='fetch' else git(repo,*args,**kwargs)
   W.git=local_git
   try:commit=R.prepare_player(repo,out,W)
   finally:W.git=git
   R.validate_player(out,{'repo':str(repo),'publicationCommit':commit},W)
   self.assertEqual(subprocess.check_output(['git','-C',str(repo),'rev-parse',commit+'^'],text=True).strip(),R.PLAYER_BASE)
   self.assertEqual(sorted(subprocess.check_output(['git','-C',str(repo),'diff','--name-only',R.PLAYER_BASE,commit],text=True).splitlines()),sorted(R.PLAYER_FILES))
   for file in ['js/farm/battle-countdown.js','js/farm/scenery.js','js/farm/farm-presentation.js','js/farm/LobbyScene.js']:
    self.assertEqual(subprocess.check_output(['git','-C',str(repo),'show',commit+':'+file]),subprocess.check_output(['git','-C',str(repo),'show',R.PLAYER_BASE+':'+file]))
   required={'js/farm/MyFarmScene.js':['farmPresentationAssets','finishSceneAssets'], 'js/farm/VisitScene.js':['presentationFarm','handoffId','renderedTargetCleanliness','const group = await ('], 'js/farm/assets.js':["typeof prepareKeys!=='function'",'farmPresentationAssets']}
   for file,markers in required.items():
    source=subprocess.check_output(['git','-C',str(repo),'show',commit+':'+file],text=True)
    for marker in markers:self.assertIn(marker,source)
   controls=subprocess.check_output(['git','-C',str(repo),'show',commit+':js/farm/archery.js'],text=True);self.assertIn('bottom-112*unit-size/2',controls);self.assertIn('melee={x,y:button.y-size-28*unit}',controls)

if __name__=='__main__':unittest.main()
