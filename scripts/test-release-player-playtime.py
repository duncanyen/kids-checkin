"""Offline bounded deployment tests: no GCP credentials, no external writes."""
import builtins,contextlib,symtable,copy,gzip,hashlib,importlib.util,io,json,subprocess,tempfile,unittest,zipfile
from pathlib import Path
from unittest import mock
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
 def test_failed_prepare_audit_never_allows_a_submitted_or_unknown_operation(self):
  spec=importlib.util.spec_from_file_location('playtime_prepare_audit',ROOT/'scripts/review-playtime-prepare-failure.py');audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
  old=subprocess.check_output(['git','-C',str(ROOT),'show','ba0b21deac5551148db0fbc3374eab81fdc29443:scripts/release-player-playtime.py'])
  helper_path=Path('/tmp/playtime-metadata-helper.py')
  if not helper_path.exists():self.skipTest('Pinned helper not locally cached')
  with tempfile.TemporaryDirectory() as directory:
   home=Path(directory);previous=home/'previous';(previous/'result').mkdir(parents=True);(previous/'release.py').write_bytes(old);(previous/'result/metadata-helper.py').write_bytes(helper_path.read_bytes())
   self.assertTrue(audit.review(previous,home)['safeForFreshPreparation'])
   # Importlib/CPython writes this during load(), before controls() can fail.
   import py_compile
   compiled=Path(py_compile.compile(str(previous/'result/metadata-helper.py'),doraise=True))
   self.assertEqual(audit.review(previous,home)['ignoredPythonCaches'],['__pycache__/'+compiled.name])
   unexpected_cache=compiled.parent/'operation.private.json';unexpected_cache.write_text('{}')
   with self.assertRaises(audit.Stop):audit.review(previous,home)
   unexpected_cache.unlink()
   unexpected_cache=compiled.parent/'unrelated.cpython-312.pyc';unexpected_cache.write_bytes(b'cache')
   with self.assertRaises(audit.Stop):audit.review(previous,home)
   unexpected_cache.unlink()
   marker=home/'.nexus-playtime-08be327-attempt.json';marker.write_text('{}')
   with self.assertRaises(audit.Stop):audit.review(previous,home)
   marker.unlink();(previous/'result/plan.private.json').write_text('{}')
   with self.assertRaises(audit.Stop):audit.review(previous,home)
   (previous/'result/plan.private.json').unlink();(previous/'release.py').write_bytes(b'unknown')
   with self.assertRaises(audit.Stop):audit.review(previous,home)
 def test_no_undefined_global_names_in_release_or_embedded_hosting(self):
  self.assertEqual(R.PROJECT,'homebasedb')
  for name,source in [('release',(ROOT/'scripts/release-player-playtime.py').read_text()),('hosting',R.HOSTING_SOURCE)]:
   tree=symtable.symtable(source,name,'exec');defined={s.get_name() for s in tree.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}|set(dir(builtins))|{'__file__','__name__'}
   def check(t):
    for symbol in t.get_symbols():
     if symbol.is_global() and symbol.is_referenced():self.assertIn(symbol.get_name(),defined,(name,t.get_name(),symbol.get_name()))
    for child in t.get_children():check(child)
   check(tree)
 def test_entire_prepare_reaches_plan_without_submitting_any_cloud_write(self):
  baseline=subprocess.check_output(['git','-C',str(ROOT),'show',R.PLAYER_BASE+':game-admin/functions/service.cjs']);buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:z.writestr('service.cjs',baseline);z.writestr('keep.txt',b'unchanged')
  read_urls=[]
  class Reply:
   def __init__(self,data):self.data=json.dumps(data).encode()
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,limit):return self.data[:limit]
  class Opener:
   def open(self,req,timeout):
    self_test.assertEqual(req.get_method(),'GET');read_urls.append(req.full_url)
    if '/releases/cloud.firestore' in req.full_url:return Reply({'rulesetName':'projects/homebasedb/rulesets/fixed'})
    if '/rulesets/fixed' in req.full_url:return Reply({'source':{'files':[{'content':(ROOT/'rules/firestore.private-farm.candidate.rules').read_text()}]}})
    return Reply({'fields':{}})
  self_test=self
  class W(ZipHelper):
   identity=staticmethod(lambda region,name:'projects/homebasedb/locations/'+region+'/functions/'+name)
   canonical=staticmethod(copy.deepcopy)
   digest=staticmethod(lambda value:R.sha(json.dumps(value,sort_keys=True).encode()))
   save=staticmethod(lambda p,v:p.write_text(json.dumps(v,sort_keys=True)))
   policy=staticmethod(lambda row:'unchanged-policy')
   closed=staticmethod(lambda *args:None)
   run=staticmethod(lambda args:b'{"bindings":[]}')
  rows={W.identity(r,n):{'name':W.identity(r,n),'serviceConfig':{'environmentVariables':{'NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true' if n=='gameOpsAdmin' else 'false'}}} for r,n in R.TARGETS}
  class Cloud:
   token='not-a-credential';opener=Opener()
   def refresh(self):pass
   def inventory(self):return copy.deepcopy(rows)
   def hosting(self):return {'unchanged':'hosting'}
   def archive(self,row):return buf.getvalue()
   def upload(self,*args):raise AssertionError('prepare cannot upload')
   def request(self,*args,**kwargs):raise AssertionError('prepare cannot submit')
  def admin_prepare(out,w):
   (out/'admin').mkdir();(out/'admin/plan.private.json').write_text('{}')
  with tempfile.TemporaryDirectory() as directory:
   out=Path(directory)/'out';out.mkdir();repo=Path(directory)/'repo';repo.mkdir()
   with mock.patch.multiple(R,load=lambda *args:W(),cloud_client=lambda w:Cloud(),main_ref=lambda w:R.PLAYER_BASE,admin_prepare=admin_prepare,prepare_player=lambda *args:'a'*40),contextlib.redirect_stdout(io.StringIO()):R.prepare(out,repo)
   plan=json.loads((out/'plan.private.json').read_text());self.assertEqual(len(plan['targets']),4);self.assertEqual(json.loads((out/'summary.json').read_text())['status'],'PLAYTIME_PREPARED_NOT_EXECUTED');self.assertFalse(list(out.rglob('*attempt*')))
   self.assertEqual(len(read_urls),10);self.assertTrue(all('/projects/homebasedb/' in url for url in read_urls))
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
