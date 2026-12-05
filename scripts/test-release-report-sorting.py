"""Offline Hosting API simulation; never contacts production."""
import gzip
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_report', ROOT/'scripts/release-report-sorting.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class Hosting:
 def __init__(self):
  self.old='sites/homebasedb/versions/old'
  self.new='sites/homebasedb/versions/new'
  self.current=self.old
  self.calls=[]
  self.config={'headers':[{'glob':'**','headers':{'X-Frame-Options':'DENY'}}],'redirects':[{'glob':'/old','location':'/index.html','statusCode':302}]}
  self.before={n:subprocess.check_output(['git','show',M.COMMIT+'^:game-admin/site/'+n],cwd=ROOT) for n in M.FILES}
  self.after={n:(ROOT/'game-admin/site'/n).read_bytes() for n in M.FILES}
  self.maps={self.old:{'/'+n:M.sha(gzip.compress(b,mtime=0)) for n,b in self.before.items()}}
  self.maps[self.old]['/refinement.js']='a'*64
  self.required=None
 def public(self,name): return (self.after if self.current==self.new else self.before)[name]
 def api(self,path,body=None,method=None,raw=False):
  self.calls.append((path,body,method,raw))
  if path=='projects/homebasedb/sites/homebasedb': return {'name':path}
  if path=='sites/homebasedb/releases?pageSize=1': return {'releases':[{'type':'DEPLOY','name':'release-'+self.current,'version':{'name':self.current}}]}
  if path in [self.old,self.new]: return {'name':path,'status':'FINALIZED','config':self.config}
  if '/files?' in path: return {'files':[{'path':p,'hash':h} for p,h in self.maps[path.split('/files?')[0]].items()]}
  if path=='sites/homebasedb/versions':
   assert body['config']==self.config
   return {'name':self.new}
  if path==self.new+':populateFiles':
   self.maps[self.new]=body['files']
   return {'uploadUrl':'https://upload-firebasehosting.googleapis.com/upload/test','uploadRequiredHashes':self.required if self.required is not None else [h for p,h in body['files'].items() if p!='/refinement.js']}
  if path.startswith('https://upload-firebasehosting.googleapis.com/'):
   assert M.sha(body)==path.rsplit('/',1)[1]
   return {}
  if path==self.new+'?updateMask=status': return {}
  if path.startswith('sites/homebasedb/releases?versionName='):
   self.current=self.new
   return {'version':{'name':self.new}}
  raise AssertionError(path)


class ReleaseTests(unittest.TestCase):
 def flow(self,host):
  temporary=tempfile.TemporaryDirectory()
  self.addCleanup(temporary.cleanup)
  home=Path(temporary.name);out=home/'evidence';out.mkdir()
  for mocked in [patch.object(M,'api',side_effect=host.api),patch.object(M,'public',side_effect=host.public),patch.object(M,'read',side_effect=lambda url:host.after[url.rsplit('/',1)[1]]),patch.dict(os.environ,{'HOME':str(home)})]:
   mocked.start();self.addCleanup(mocked.stop)
  M.prepare(out)
  return out
 def test_preserves_all_other_files_config_and_postcheck_is_readonly(self):
  host=Hosting();out=self.flow(host)
  self.assertTrue(M.execute(out))
  self.assertEqual(host.maps[host.new]['/refinement.js'],'a'*64)
  self.assertEqual(len([c for c in host.calls if c[0].startswith('sites/homebasedb/releases?versionName=')]),1)
  start=len(host.calls);self.assertTrue(M.postcheck(out))
  self.assertTrue(all(body is None and method is None for _,body,method,_ in host.calls[start:]))
  self.assertFalse(any('cloudfunctions' in path or 'iam' in path for path,_,_,_ in host.calls))
  with self.assertRaises(M.Stop): M.execute(out)
  self.assertEqual(len([c for c in host.calls if c[0].startswith('sites/homebasedb/releases?versionName=')]),1)
 def test_changed_asset_or_live_release_blocks_all_mutations(self):
  host=Hosting();out=self.flow(host)
  (out/'after/report.js').write_text('tampered')
  with self.assertRaisesRegex(M.Stop,'ASSET_CHANGED'): M.execute(out)
  self.assertTrue(all(body is None for _,body,_,_ in host.calls))
 def test_unexpected_upload_does_not_publish(self):
  host=Hosting();host.required=['b'*64];out=self.flow(host)
  with self.assertRaisesRegex(M.Stop,'OLD_FILE_UPLOAD'): M.execute(out)
  self.assertEqual(host.current,host.old)
  self.assertFalse(any('releases?versionName=' in path for path,_,_,_ in host.calls))
 def test_version_identity_is_fixed(self):
  for value in ['sites/other/versions/new','sites/homebasedb/versions/a/b','https://untrusted.test']:
   with self.assertRaises(M.Stop):M.version_name(value)


if __name__=='__main__':unittest.main()
