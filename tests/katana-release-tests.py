import contextlib,copy,importlib.util,io,json,os,subprocess,tempfile,time,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def mod(n,p):
 spec=importlib.util.spec_from_file_location(n,ROOT/p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
T=mod('katana_release','scripts/release-katana-sale.py');W=mod('katana_helper','scripts/release-weekly-rankings-20261130.py')
def archive():
 old=subprocess.check_output(['git','-C',str(ROOT),'show',T.PLAYER_BASE+':js/farm/combat-rules.js']);new=(ROOT/'js/farm/combat-rules.js').read_bytes();buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w') as z:z.writestr('game/combat-rules.js',old);z.writestr('farm-combat.cjs',b'preserve deployed entry fix');z.writestr('game/ranking-core.js',b'preserve live ranking');z.writestr('weapon-instance-config.cjs',b'keep original defaults')
 return buf.getvalue(),{'game/combat-rules.js':new}
class Cases(unittest.TestCase):
 def row(self,r,n):return {'name':W.identity(r,n),'state':'ACTIVE','environment':'GEN_2','buildConfig':{'runtime':'nodejs22','entryPoint':n,'source':{'storageSource':{'bucket':'old','object':'s','generation':'1'}}},'serviceConfig':{'revision':'old','service':f'projects/homebasedb/locations/{r}/services/{n.lower()}','environmentVariables':{'NEXUS_PRIVATE_IDENTITY_ENABLED':'true','NEXUS_FARM_BACKEND_ENABLED':'true','NEXUS_REFINEMENT_RELEASE_CONTROL_ENABLED':'true','NEXUS_REFINEMENT_STATISTICS_ENABLED':'false','KEEP':'custom'},'secretEnvironmentVariables':[{'key':'KEEP_SECRET','version':'latest'}]}}
 def prepared(self,out):
  old,new=archive();updated,manifest=T.patch_archive(old,new,W);(out/'replacement/game').mkdir(parents=True);(out/'replacement/game/combat-rules.js').write_bytes(new['game/combat-rules.js']);targets=[]
  for r,n in T.TARGETS:
   prefix=r+'-'+n;row=self.row(r,n);(out/(prefix+'-before.zip')).write_bytes(old);(out/(prefix+'-new.zip')).write_bytes(updated);W.save(out/(prefix+'-before.private.json'),row);targets.append({'region':r,'function':n,'metadataHash':W.digest(row),'beforeSha256':T.sha(old),'newSha256':T.sha(updated),'manifest':manifest,'policyHash':'policy'})
  other={'name':'other','state':'ACTIVE'};p={'project':'homebasedb','candidate':T.COMMIT,'toolSha256':T.sha(Path(T.__file__).read_bytes()),'createdAt':time.time(),'targets':targets,'protected':{'other':W.digest(other)},'hosting':{'name':'same'},'main':T.PLAYER_BASE,'repo':str(out),'publicationCommit':'b'*40};W.save(out/'plan.private.json',p);(out/'plan.sha256').write_text(W.digest(p));return old,updated,other
 def test_catalog_patch_is_exact_and_rejects_unknown_base(self):
  old,new=archive();updated,m=T.patch_archive(old,new,W);b=W.archive_map(old);self.assertEqual({p for p in b if b[p]!=m[p]},{'game/combat-rules.js'});self.assertEqual(b['farm-combat.cjs'],m['farm-combat.cjs']);self.assertEqual(b['game/ranking-core.js'],m['game/ranking-core.js']);self.assertRaises(T.Stop,T.patch_archive,updated,new,W)
 def test_two_file_player_commit_keeps_existing_tree_and_worktree_untouched(self):
  with tempfile.TemporaryDirectory() as tmp:
   repo=Path(tmp)/'repo.git';out=Path(tmp)/'out';out.mkdir();subprocess.run(['git','clone','--shared','--bare',str(ROOT),str(repo)],check=True,capture_output=True);before=W.git(repo,'rev-parse','refs/heads/main');original=W.git
   def git(repo,*args,**kwargs):
    args=list(args)
    if args[0]=='fetch':args=[str(ROOT) if x==T.REMOTE else x for x in args]
    return original(repo,*args,**kwargs)
   with patch.object(W,'git',side_effect=git):
    commit=T.prepare_player(repo,out,W);T.validate_player(out,{'repo':str(repo),'publicationCommit':commit},W)
   self.assertEqual(W.git(repo,'rev-parse',commit+'^'),T.PLAYER_BASE);self.assertEqual(set(W.git(repo,'diff','--name-only',T.PLAYER_BASE,commit).splitlines()),set(T.PLAYER_FILES));self.assertEqual(W.git(repo,'rev-parse','refs/heads/main'),before)
 def test_four_backend_updates_precede_player_push_and_postcheck_never_writes(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);old,new,other=self.prepared(out);states=set();calls=[];head={'value':T.PLAYER_BASE};case=self
   class Cloud:
    def describe(self,r,n):
     row=case.row(r,n)
     if (r,n) in states:row['serviceConfig']['revision']='new'
     return row
    def inventory(self):return {**{W.identity(r,n):self.describe(r,n) for r,n in T.TARGETS},'other':other}
    def hosting(self):return {'name':'same'}
    def archive(self,row):return new if row['serviceConfig']['revision']=='new' else old
    def upload(self,r,data):case.assertEqual(data,new);calls.append(('upload',r));return {'bucket':'upload','object':'s','generation':'2'}
    def request(self,url,body,method):
     case.assertEqual(method,'PATCH');case.assertTrue(url.endswith('?updateMask=buildConfig.source'));case.assertEqual(set(body),{'name','buildConfig'});case.assertEqual(set(body['buildConfig']),{'source'});parts=body['name'].split('/');states.add((parts[3],parts[5]));calls.append(('PATCH',parts[3],parts[5]));return {'name':'op'}
   def publish(out,p,w):
    self.assertEqual(states,set(T.TARGETS));calls.append(('PUBLISH',));head['value']=p['publicationCommit']
   with patch.object(T,'load',return_value=W),patch.object(W,'Cloud',Cloud),patch.object(W,'policy',return_value='policy'),patch.object(W,'wait_operation'),patch.object(T,'main_ref',side_effect=lambda w:head['value']),patch.object(T,'validate_player'),patch.object(T,'publish_player',side_effect=publish),patch.object(T,'public_check',return_value=[{'matches':True},{'matches':True}]),patch.object(Path,'home',return_value=out),patch.dict(os.environ,{'NEXUS_KATANA_RELEASE_APPROVAL':'APPROVE_KATANA_FOUR_FUNCTIONS_THEN_TWO_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
    self.assertTrue(T.execute(out));self.assertEqual([x[1:] for x in calls if x[0]=='PATCH'],T.TARGETS);self.assertEqual(calls[-1],('PUBLISH',));before=list(calls);self.assertTrue(T.execute(out,True));self.assertEqual(calls,before);self.assertRaises(T.Stop,T.execute,out);self.assertEqual(calls,before)
 def test_missing_approval_blocks_every_write(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);self.prepared(out)
   with patch.object(T,'bindings',return_value=(json.loads((out/'plan.private.json').read_text()),W)),patch.object(W,'Cloud') as cloud,patch.object(T,'publish_player') as publish,patch.dict(os.environ,{'NEXUS_KATANA_RELEASE_APPROVAL':''}):
    self.assertRaisesRegex(T.Stop,'APPROVAL',T.execute,out);publish.assert_not_called();cloud.return_value.upload.assert_not_called()
 def test_failed_backend_postcheck_blocks_player_even_after_four_source_updates(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);self.prepared(out);plan=json.loads((out/'plan.private.json').read_text());rows={**{W.identity(r,n):self.row(r,n) for r,n in T.TARGETS},'other':{'name':'other','state':'ACTIVE'}}
   with patch.object(T,'bindings',return_value=(plan,W)),patch.object(W,'Cloud') as cls,patch.object(W,'policy',return_value='policy'),patch.object(W,'wait_operation'),patch.object(T,'main_ref',return_value=T.PLAYER_BASE),patch.object(T,'verify'),patch.object(T,'backend_checks',return_value=([{'verified':False}],True,True)),patch.object(T,'publish_player') as publish,patch.object(Path,'home',return_value=out),patch.dict(os.environ,{'NEXUS_KATANA_RELEASE_APPROVAL':'APPROVE_KATANA_FOUR_FUNCTIONS_THEN_TWO_PLAYER_FILES'}),contextlib.redirect_stdout(io.StringIO()):
    cloud=cls.return_value;cloud.inventory.return_value=rows;cloud.hosting.return_value=plan['hosting'];cloud.describe.side_effect=lambda r,n:self.row(r,n);cloud.upload.return_value={'bucket':'b','object':'o','generation':'1'};cloud.request.return_value={'name':'op'}
    self.assertRaisesRegex(T.Stop,'BACKEND_NOT_VERIFIED',T.execute,out);self.assertEqual(cloud.request.call_count,4);publish.assert_not_called()
 def test_pages_pending_only_reports_and_does_not_repeat_deployment(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp);self.prepared(out);p=json.loads((out/'plan.private.json').read_text())
   with patch.object(T,'backend_checks',return_value=([{'verified':True} for _ in range(4)],True,True)),patch.object(T,'main_ref',return_value=p['publicationCommit']),patch.object(T,'public_check',return_value=[{'matches':False},{'matches':True}]),contextlib.redirect_stdout(io.StringIO()):self.assertFalse(T.postcheck(out,p,W,None))
   report=json.loads((out/'postcheck-summary.json').read_text());self.assertTrue(report['mainPublished']);self.assertFalse(report['publicArtifactsVerified']);self.assertEqual(report['functionsVerified'],4);self.assertFalse(report['automaticRetry'])
 def test_unknown_player_main_cannot_be_overwritten(self):
  with tempfile.TemporaryDirectory() as tmp:
   with patch.object(T,'validate_player'),patch.object(T,'main_ref',return_value='changed'),patch.object(W,'git') as git:self.assertRaisesRegex(T.Stop,'MAIN_CHANGED',T.publish_player,Path(tmp),{},W);git.assert_not_called()
if __name__=='__main__':unittest.main()
