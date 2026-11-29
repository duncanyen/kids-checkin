import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location('prep',ROOT/'scripts/prepare-player-compat-commands.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_GIT=shutil.which('git')

class Tests(unittest.TestCase):
 def setup_repo(self,root):
  repo=root/'objects.git';subprocess.run([REAL_GIT,'clone','--bare','--shared',str(ROOT),str(repo)],check=True,capture_output=True)
  m.git(repo,'remote','set-url','origin',m.REMOTE)
  m.git(repo,'update-ref','refs/heads/main',m.load_builder().BASE)
  before=m.git(repo,'rev-parse','refs/heads/main')
  with contextlib.redirect_stdout(io.StringIO()):plan=m.prepare(repo,root/'prepared')
  self.assertEqual(m.git(repo,'rev-parse','refs/heads/main'),before)
  return repo,plan,root/'prepared'
 def test_prepared_commits_exact_scope_parent_history_bundle_and_no_main_write(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo,p,out=self.setup_repo(root)
   self.assertEqual(m.git(repo,'rev-parse',p['publicationCommit']+'^'),p['baseCommit'])
   self.assertEqual(m.git(repo,'rev-parse',p['rollbackCommit']+'^'),p['publicationCommit'])
   self.assertEqual(m.git(repo,'rev-parse',p['rollbackCommit']+'^{tree}'),m.git(repo,'rev-parse',p['baseCommit']+'^{tree}'))
   self.assertEqual(len(m.git(repo,'diff','--name-only',p['baseCommit'],p['publicationCommit']).splitlines()),38)
   self.assertTrue((out/'prepared-commits.bundle').stat().st_size>0)
   for row in p['files']:
    old=out/'original-files'/row['path']
    if row['baseSha256'] is None:self.assertFalse(old.exists())
    else:self.assertEqual(m.hashlib.sha256(old.read_bytes()).hexdigest(),row['baseSha256'])
   for s in out.glob('*.sh'):subprocess.run(['bash','-n',str(s)],check=True)
   for s in out.glob('*.py'):compile(s.read_text(),str(s),'exec')
   self.assertFalse(p['published']);self.assertFalse(p['rollbackSafetyVerified'])
 def test_publication_without_approval_stops_before_network(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo,p,out=self.setup_repo(root)
   r=subprocess.run(['bash',str(out/'publish-after-approval.sh')],capture_output=True,text=True,env={**os.environ,'NEXUS_PLAYER_APPROVAL':''})
   self.assertNotEqual(r.returncode,0);self.assertIn('not authorized',r.stdout)
 def test_false_or_stale_rollback_evidence_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo,p,out=self.setup_repo(root);template=out/'rollback-evidence-template.json'
   r=subprocess.run(['python3',str(out/'rollback-evidence.py'),str(template)],capture_output=True,text=True)
   self.assertNotEqual(r.returncode,0)
   data=json.loads(template.read_text());data.update({k:True for k in ['noV2FarmsVerified','noUnresolvedTransactionsVerified','affectedTabsSafelyStoppedAndRefreshed','separateRollbackApproved']})
   data.update(operator='fixture-reviewer',evidenceReferences=['synthetic-evidence'],verifiedAt='2026-01-01T00:00:00Z');template.write_text(json.dumps(data))
   r=subprocess.run(['python3',str(out/'rollback-evidence.py'),str(template)],capture_output=True,text=True)
   self.assertNotEqual(r.returncode,0);self.assertIn('older than',r.stderr)
 def test_local_bare_publish_drift_marker_and_separate_rollback(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo,p,out=self.setup_repo(root)
   remote=root/'remote.git';subprocess.run([REAL_GIT,'clone','--bare','--shared',str(repo),str(remote)],check=True,capture_output=True)
   bins=root/'bin';bins.mkdir();home=root/'home';home.mkdir()
   # Route only this test's git origin transport to a local bare repository.
   gitwrapper=bins/'git';gitwrapper.write_text('#!/usr/bin/env python3\nimport os,sys\na=sys.argv[1:]\nif "ls-remote" in a or "push" in a:a=[os.environ["TEST_REMOTE"] if x=="origin" else x for x in a]\nos.execv('+repr(REAL_GIT)+',['+repr(REAL_GIT)+']+a)\n');gitwrapper.chmod(0o700)
   gh=bins/'gh';gh.write_text('#!/usr/bin/env python3\nimport json\nprint(json.dumps({"source":{"branch":"main","path":"/"},"build_type":"legacy"}))\n');gh.chmod(0o700)
   # These two network helpers are fixtures here; no real public/GCP endpoints used.
   (out/'check-public.py').write_text('print("fixture public content verified")\n')
   (out/'check-backend.py').write_text('print("fixture existing backend unchanged")\n')
   env={**os.environ,'HOME':str(home),'PATH':str(bins)+os.pathsep+os.environ['PATH'],'TEST_REMOTE':str(remote),'NEXUS_PLAYER_APPROVAL':'APPROVE_PLAYER_COMPAT_38_CLOSED'}
   pre=subprocess.run(['bash',str(out/'preflight-only.sh')],env=env,capture_output=True,text=True)
   self.assertEqual(pre.returncode,0,pre.stdout+pre.stderr);self.assertEqual(m.git(remote,'rev-parse','main'),p['baseCommit'])
   self.assertFalse((home/'.nexus-player-compat-publication-attempt.json').exists())
   r=subprocess.run(['bash',str(out/'publish-after-approval.sh')],env=env,capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr)
   self.assertEqual(m.git(remote,'rev-parse','refs/heads/main'),p['publicationCommit'])
   self.assertTrue((home/'.nexus-player-compat-publication-attempt.json').exists())
   again=subprocess.run(['bash',str(out/'publish-after-approval.sh')],env=env,capture_output=True,text=True)
   self.assertNotEqual(again.returncode,0);self.assertIn('Previous attempt',again.stdout)
   denied=subprocess.run(['bash',str(out/'rollback-after-separate-approval.sh')],env=env,capture_output=True,text=True)
   self.assertNotEqual(denied.returncode,0);self.assertEqual(m.git(remote,'rev-parse','main'),p['publicationCommit'])
   evidence=json.loads((out/'rollback-evidence-template.json').read_text())
   for k in ['noV2FarmsVerified','noUnresolvedTransactionsVerified','affectedTabsSafelyStoppedAndRefreshed','separateRollbackApproved']:evidence[k]=True
   evidence.update(operator='fixture-reviewer',verifiedAt=dt.datetime.now(dt.timezone.utc).isoformat(),evidenceReferences=['synthetic local test only'])
   f=root/'fixture-evidence.json';f.write_text(json.dumps(evidence));env.update(NEXUS_PLAYER_ROLLBACK_APPROVAL='APPROVE_REVIEWED_PLAYER_ROLLBACK',NEXUS_ROLLBACK_EVIDENCE=str(f))
   r=subprocess.run(['bash',str(out/'rollback-after-separate-approval.sh')],env=env,capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertEqual(m.git(remote,'rev-parse','main'),p['rollbackCommit'])
 def test_drift_cannot_publish_and_no_force_or_reset_in_scripts(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);repo,p,out=self.setup_repo(root)
   for s in out.glob('*.sh'):
    self.assertNotIn('--force',s.read_text());self.assertNotIn('reset --hard',s.read_text())
   # A remote with an unrelated child of base rejects the prepared sibling without force.
   remote=root/'remote.git';subprocess.run([REAL_GIT,'clone','--bare','--shared',str(repo),str(remote)],check=True,capture_output=True)
   env={**os.environ,'GIT_AUTHOR_NAME':'fixture','GIT_AUTHOR_EMAIL':'f@localhost','GIT_COMMITTER_NAME':'fixture','GIT_COMMITTER_EMAIL':'f@localhost'}
   other=m.git(remote,'commit-tree',m.git(repo,'rev-parse',p['baseCommit']+'^{tree}'),'-p',p['baseCommit'],env=env,input=b'other concurrent change\n')
   m.git(remote,'update-ref','refs/heads/main',other)
   r=subprocess.run([REAL_GIT,'-C',str(repo),'push',str(remote),p['publicationCommit']+':refs/heads/main'],capture_output=True,text=True)
   self.assertNotEqual(r.returncode,0);self.assertEqual(m.git(remote,'rev-parse','main'),other)
if __name__=='__main__':unittest.main()
