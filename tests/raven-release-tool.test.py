"""Offline guards only. No credentials, cloud calls, deploys or pushes."""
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
 def test_unknown_source_or_duplicate_new_module_cannot_be_replaced(self):
  before={**self.before,'farm-combat.cjs':b'an unreviewed production change'}
  with self.assertRaisesRegex(R.Stop,'CURRENT_SOURCE'):R.patch_archive(self.archive(before),self.new,W,'gameOpsFarmTransaction')
  with self.assertRaisesRegex(R.Stop,'ALREADY_EXISTS'):R.patch_archive(self.archive({**self.before,'game/raven-core.js':b'already here'}),self.new,W,'gameOpsFarmTransaction')
  with self.assertRaisesRegex(R.Stop,'HASH_MISMATCH'):R.patch_archive(self.archive(self.before),{**self.new,'farm-combat.cjs':b'changed replacement'},W,'gameOpsFarmTransaction')
 def test_fixed_artifact_manifest_and_additive_scope(self):
  self.assertEqual(R.HELPER_SHA,hashlib.sha256((ROOT/'scripts/release-weekly-rankings-20261130.py').read_bytes()).hexdigest())
  self.assertEqual(len(R.TARGETS),4)
  for name,digest in R.PLAYER_FILES.items():self.assertEqual(hashlib.sha256(subprocess.check_output(['git','show',R.PLAYER_COMMIT+':'+name],cwd=ROOT)).hexdigest(),digest)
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
if __name__=='__main__':unittest.main()
