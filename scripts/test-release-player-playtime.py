"""Offline bounded deployment tests: no GCP credentials, no external writes."""
import copy,gzip,hashlib,importlib.util,io,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
s=importlib.util.spec_from_file_location('playtime_release',ROOT/'scripts/release-player-playtime.py');R=importlib.util.module_from_spec(s);s.loader.exec_module(R)
class ZipHelper:
 @staticmethod
 def zip_entries(data):
  z=zipfile.ZipFile(io.BytesIO(data));return z,z.infolist()
 @staticmethod
 def archive_map(data):
  with zipfile.ZipFile(io.BytesIO(data)) as z:return {n:R.sha(z.read(n)) for n in z.namelist()}
class ScopeTests(unittest.TestCase):
 def test_four_existing_targets_and_candidate_frontend(self):
  self.assertEqual(R.TARGETS,[(r,n) for r in ['asia-east1','asia-southeast1'] for n in ['gameOpsAdmin','gameOpsAnnouncements']])
  self.assertEqual(set(R.SPEC['newFiles']),{'playtime.cjs'})
  self.assertEqual(R.SPEC['verification']['sourceSha256'],R.sha((ROOT/'game-admin/functions/playtime.cjs').read_bytes()))
  for f,h in R.PLAYER_FILES.items():
   self.assertTrue(f.startswith('js/farm/'));self.assertEqual(R.sha((ROOT/f).read_bytes()),h)
 def test_source_patch_preserves_unrelated_live_game_features(self):
  sources=[subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':game-admin/functions/service.cjs'])]
  live=Path('/workspace/kids-checkin-card-development/game-admin/functions/service.cjs')
  if live.exists():sources.append(live.read_bytes())
  for source in sources:
   b=io.BytesIO()
   with zipfile.ZipFile(b,'w') as z:z.writestr('service.cjs',source);z.writestr('cards.cjs',b'preserve existing card configuration and features');z.writestr('game/raven-core.js',b'preserve deployed combat model')
   after,m=R.patch_archive(b.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
   with zipfile.ZipFile(io.BytesIO(after)) as z:
    self.assertEqual(z.read('cards.cjs'),b'preserve existing card configuration and features');self.assertEqual(z.read('game/raven-core.js'),b'preserve deployed combat model');self.assertIn(b"action==='playtimeHeartbeat'",z.read('service.cjs'));self.assertIn(b"action==='playtimeReport'",z.read('service.cjs'))
   with self.assertRaises(R.Stop):R.patch_archive(after,R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
 def test_unknown_backend_context_stops(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:z.writestr('service.cjs','unreviewed backend')
  with self.assertRaises(R.Stop):R.patch_archive(b.getvalue(),R.SPEC['patches'],ZipHelper,'gameOpsAdmin')
 def test_admin_overlay_keeps_live_features_files_config_and_integrity(self):
  with tempfile.TemporaryDirectory() as d:
   out=Path(d);h=R.admin_helper(out)
   for source in ['main','live-development']:
    files={}
    for f in h.PATCHED_FILES:
     if source=='main':data=subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':game-admin/site/'+f])
     else:
      p=Path('/workspace/kids-checkin-card-development/game-admin/site')/f
      if not p.exists():break
      data=p.read_bytes()
     files[f]=data
    if len(files)!=3:continue
    files['styles.css']=b'preserve all existing hosted files'
    baseline={'version':{'name':'sites/homebasedb/versions/fixed-before'},'type':'DEPLOY'};mapping={'/'+n:R.sha(gzip.compress(v,mtime=0)) for n,v in files.items()}
    h.live=lambda:copy.deepcopy(baseline);h.api=lambda name:{'status':'FINALIZED','config':{'headers':[{'source':'**','headers':[{'key':'X-Frame-Options','value':'DENY'}]}]}};h.file_map=lambda name:copy.deepcopy(mapping);h.public=lambda name:files[name]
    folder=out/source;folder.mkdir();h.prepare(folder);plan=h.validate(folder)
    self.assertEqual(plan['files']['/styles.css'],mapping['/styles.css']);self.assertEqual(set(plan['files'])-set(mapping),{'/playtime.js'});self.assertEqual(plan['config']['headers'][0]['headers'][0]['value'],'DENY')
    self.assertIn(b'data-view="playtime"',(folder/'after/index.html').read_bytes())
    for name in ['app.js','management.js','playtime.js']:subprocess.run(['node','--check',str(folder/'after'/name)],check=True,capture_output=True)
    if source=='live-development':self.assertIn(b'createRefinementUI',(folder/'after/management.js').read_bytes());self.assertIn(b'data-view="cards"',(folder/'after/index.html').read_bytes())
    (folder/'after/app.js').write_bytes(b'tampered')
    with self.assertRaises(h.Stop):h.validate(folder)
 def test_unknown_admin_context_stops(self):
  with tempfile.TemporaryDirectory() as d:
   h=R.admin_helper(Path(d))
   with self.assertRaises(h.Stop):h.patch_admin('app.js',b'unreviewed Admin')
if __name__=='__main__':unittest.main()
