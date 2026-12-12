"""Offline release contracts; no network or production credentials are used."""
import argparse,copy,gzip,hashlib,importlib.util,io,json,tempfile,zipfile,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--fixture-functions',required=True,type=Path);p.add_argument('--metadata-helper',required=True,type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[1]
def module(name,path):
 s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
r=module('christmas_release',root/'scripts/release-christmas-festival.py');w=module('metadata',a.metadata_helper)
assert hashlib.sha256(a.metadata_helper.read_bytes()).hexdigest()==r.HELPER_SHA
r.COMMIT=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
with tempfile.TemporaryDirectory(prefix='christmas-release-contract.') as folder:
 out=Path(folder);buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
  for file in a.fixture_functions.rglob('*'):
   if file.is_file() and 'node_modules' not in file.parts:z.write(file,str(file.relative_to(a.fixture_functions)))
 before=buf.getvalue();old=w.archive_map(before)
 for region,name in r.TARGETS:
  patched,manifest=r.patch_archive(before,r.SPEC['patches'],w,name)
  changed={n for n in old if old[n]!=manifest[n]};assert changed==set(r.SPEC['targetFiles'][name]);assert set(manifest)-set(old)==set(r.SPEC['newFiles'])
  try:r.patch_archive(patched,r.SPEC['patches'],w,name)
  except (ValueError,w.Stop):pass
  else:raise AssertionError('Repeated source patch was accepted')
  r.source_contract(out,root,w,region+'-'+name,patched)
 h=r.admin_helper(out);current={'type':'DEPLOY','version':{'name':'sites/homebasedb/versions/testbase'}};config={'headers':[{'glob':'**','headers':{'X-Test-Preserved':'yes'}}]}
 files={}
 for name in ['management.js','app.js','index.html']:
  data=(root/'game-admin/site'/name).read_bytes()
  if name=='management.js':
   data=data.replace(b"import {mountChristmasSettings} from './christmas.js';\n",b'').replace(b'        mountChristmasSettings({parent:root,api,node,button,edit,formatTime,wallTime,utc});\n',b'')
  files[name]=data
 old_map={'/'+n:hashlib.sha256(gzip.compress(b,mtime=0)).hexdigest() for n,b in files.items()};old_map['/unrelated.txt']='a'*64
 h.live=lambda:copy.deepcopy(current);h.file_map=lambda name:dict(old_map);h.public=lambda name:files[name];h.api=lambda *args,**kwargs:{'status':'FINALIZED','config':copy.deepcopy(config)}
 admin=out/'admin';admin.mkdir();h.prepare(admin);plan=h.validate(admin)
 assert set(plan['changedFiles'])=={'management.js','app.js','index.html','christmas.js'}
 assert plan['config']==config and plan['files']['/unrelated.txt']=='a'*64
 assert (admin/'after/christmas.js').read_bytes()==(root/'game-admin/site/christmas.js').read_bytes()
 assert b'mountChristmasSettings' in (admin/'after/management.js').read_bytes()
 assert b'20261212-christmas-v1' in (admin/'after/app.js').read_bytes()
 for name in r.PLAYER_FILES:assert r.sha((root/name).read_bytes())==r.PLAYER_FILES[name]
 print(json.dumps({'offlineSourceContractsPassed':True,'hostingOverlayPassed':True,'unchangedFilesPreserved':True,'playerFileHashesPassed':len(r.PLAYER_FILES),'productionReads':False,'productionWrites':False},indent=2))
