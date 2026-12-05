const{test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),{webcrypto}=require('node:crypto');
const P=require('../scripts/prepare-approved-seven-publication.cjs'),publish=require('../scripts/lib/seven-admission-browser.cjs');
function fixture(){
 const flags={instances:true,refinement:true,combat:true,reset:false,stoneSources:true},old={schemaVersion:1,flags,allowlist:[{uid:'old',accountId:'old',groupId:'old'}]},config={...old,allowlist:[...old.allowlist,...Array.from({length:7},(_,i)=>({uid:'p'+i,accountId:'a'+i,groupId:'g'+i}))]};
 const evidence={config:Object.fromEntries(['refining','stones','reset'].map(k=>[k,{config:{version:'v1',kind:k},revision:1}]))},payload={config,reason:'approved seven farms',expectedRevision:4,confirm:true,confirmationHash:'preview-hash'},
  binding={currentRelease:{config:old,revision:4,version:'old-version'},configEvidenceHash:P.fingerprint(evidence),publication:{payload,preview:{nextRevision:5,confirmationHash:'preview-hash'}}};
 const reviewHash=P.fingerprint(binding),requestId='seven-'+reviewHash,version='release-'+P.sha(P.OPERATOR+':'+requestId),packet={reviewHash,binding,operatorUid:P.OPERATOR,requestId,version,preflightAt:1000000,expiresAt:1300000,configEvidence:evidence};
 // Fixture-only VM replaces the approval constant with the hash of synthetic private data.
 // Production has no test mode, injectable approval hash, credential or network override.
 const run=vm.runInNewContext('('+publish.toString().replace(P.APPROVED,reviewHash)+')',{TextEncoder,Uint8Array});
 const values=new Map(),calls=[];let published=false;
 const current=()=>({serverGateEnabled:true,revision:published?5:4,version:published?version:'old-version',config:published?config:old});
 const deps={origin:'https://homebasedb.web.app',crypto:webcrypto,storage:{getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v)},now:()=>1000100,
  identity:async()=>({uid:P.OPERATOR,admin:true}),report:()=>{},api:async(action,p,id)=>{calls.push({action,p,id});
   if(action==='refinementReleaseStatus')return current();
   if(action==='refinementOverview')return{bundle:Object.fromEntries(Object.entries(evidence.config).map(([k,v])=>[k,v.config])),revisions:{refining:1,stones:1,reset:1},permissions:{read:true,edit:true,publish:true,risk:true}};
   if(action==='refinementPreviewRelease')return{...p,previousVersion:'old-version',nextRevision:5,confirmationHash:'preview-hash',serverGateEnabled:true};
   if(action==='refinementPublishRelease'){assert.equal(values.size,1);published=true;return{revision:5,version};}
   throw Error('unexpected action');}};
 return{packet,deps,calls,run,values,current,setPublished:v=>published=v};
}
test('only read timestamps may drift; assets, configuration, runtime, scope and revision require a new review',()=>{
 const b={checkedAt:'old',selectedAssets:[{readTime:'old',assetEvidenceHash:'asset',revision:0}],runtimeHash:'runtime',configEvidenceHash:'cfg',currentRelease:{revision:4}};
 const time=structuredClone(b);time.checkedAt='new';time.selectedAssets[0].readTime='new';assert.doesNotThrow(()=>P.unchanged(b,time));
 for(const change of [b=>b.selectedAssets[0].revision++,b=>b.configEvidenceHash='other',b=>b.runtimeHash='other',b=>b.currentRelease.revision++,b=>b.selectedAssets[0].assetEvidenceHash='changed']){
  const other=structuredClone(b);change(other);assert.throws(()=>P.unchanged(b,other),/CHANGED_NO_PUBLICATION/);
 }
});
test('official preview then one publication; marker reserved first; rerun cannot send again',async()=>{
 const f=fixture(),r=await f.run(f.packet,f.deps);assert.equal(r.officialStatusVerified,true);assert.equal(r.allowlistCount,8);
 assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,1);assert.equal(f.calls.find(c=>c.action==='refinementPublishRelease').id,f.packet.requestId);
 await assert.rejects(f.run(f.packet,f.deps),/ATTEMPT_ALREADY/);assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,1);
});
test('lost publish response uses status only; never retry, pause or rollback',async()=>{
 const f=fixture(),api=f.deps.api;f.deps.api=async(...a)=>{const result=await api(...a);if(a[0]==='refinementPublishRelease')throw Error('response lost');return result;};
 const r=await f.run(f.packet,f.deps);assert.equal(r.officialStatusVerified,true);assert.equal(r.publishedResponseReceived,false);assert.equal(r.automaticRetry,false);
 assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,1);assert.ok(!f.calls.some(c=>/Pause|Restore|Reconcile/.test(c.action)));
});
test('ambiguous failed publication stays attempted; changes during official preview and deadline crossing block the mutation',async()=>{
 const f=fixture(),api=f.deps.api;f.deps.api=async(...a)=>{if(a[0]==='refinementPublishRelease'){f.calls.push({action:a[0]});throw Error('network disconnected');}return api(...a);};
 const r=await f.run(f.packet,f.deps);assert.equal(r.status,'SEVEN_ADMISSION_POSTCHECK_REQUIRED_NO_RESUBMIT');assert.equal(r.officialStatusVerified,false);
 await assert.rejects(f.run(f.packet,f.deps),/ATTEMPT_ALREADY/);assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,1);
 for(const expire of [false,true]){const f=fixture(),api=f.deps.api;let reads=0;f.deps.api=async(...a)=>{
  const r=await api(...a);if(a[0]==='refinementOverview'&&++reads===2&&!expire)r.revisions.refining=2;
  if(a[0]==='refinementPreviewRelease'&&expire)f.deps.now=()=>f.packet.expiresAt;return r;
 };await assert.rejects(f.run(f.packet,f.deps));assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,0);}
});
test('expired preparation, wrong administrator, changed flags/config/preview and packet tampering stop before publish',async()=>{
 for(const change of [
  f=>f.deps.now=()=>1300000,
  f=>f.deps.identity=async()=>({uid:'other',admin:true}),
  f=>f.packet.binding.publication.payload.config.flags.reset=true,
  f=>f.packet.configEvidence.config.stones.config.version='changed',
  f=>{const api=f.deps.api;f.deps.api=async(...a)=>{const r=await api(...a);if(a[0]==='refinementOverview')r.revisions.stones=2;return r;};},
  f=>{const api=f.deps.api;f.deps.api=async(...a)=>{const r=await api(...a);if(a[0]==='refinementPreviewRelease')r.confirmationHash='wrong';return r;};},
  f=>f.deps.origin='https://other.example'
 ]){const f=fixture();change(f);await assert.rejects(f.run(f.packet,f.deps));assert.equal(f.calls.filter(c=>c.action==='refinementPublishRelease').length,0);}
});
test('production packet uses stable 70-character request and no password/token; browser code uses official same-origin runtime',()=>{
 const p=P.packet({binding:{}},{config:{}}),source=P.browserScript(publish,p);assert.equal(p.requestId.length,70);assert.match(source,/runtime\.js\?v=20261116-taiwan/);
 assert.doesNotMatch(source,/print-access-token|createCustomToken|setCustomUserClaims|signInWithCustomToken/);
 assert.equal(Object.keys(p).some(k=>/password|token/i.test(k)),false);
});
test('form preserves existing first row, lists selected seven in review order, and retains exact reason and semantic preview',()=>{
 const Form=require('../scripts/lib/seven-admission-form.cjs'),Release=require('../game-admin/functions/refinement-release.cjs'),f=fixture();
 const actors=f.packet.binding.publication.payload.config.allowlist.slice(1);
 f.packet.binding.selectedAssets=actors.map(a=>({scopeHash:P.sha(JSON.stringify([a.uid,a.groupId,a.accountId]))}));
 const data=Form.fields(f.packet);assert.equal(data.rows.length,8);assert.equal(data.rows[0].uid,'old');assert.equal(data.rows[0].preserved,true);
 assert.deepEqual(data.rows.slice(1).map(r=>r.uid),actors.map(a=>a.uid));assert.equal(data.payload.reason,f.packet.binding.publication.payload.reason);
 assert.equal(P.fingerprint(Release.validate(data.payload.config)),P.fingerprint(Release.validate(f.packet.binding.publication.payload.config)));
 const text=Form.text(f.packet,data);assert.match(text,/不是程式碼/);assert.match(text,/確認白名單發布/);assert.doesNotMatch(text,/F12|Console|async\(\)|<script/);
 const bad=structuredClone(f.packet);bad.binding.selectedAssets[0].scopeHash='wrong';assert.throws(()=>Form.fields(bad),/EXACT_SELECTED_SCOPE/);
});
test('read-only diagnostics preserve numeric gRPC code AND message/details, identify completed stages, and redact tokens',()=>{
 const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),dir=fs.mkdtempSync(path.join(os.tmpdir(),'seven-diagnostic-'));
 try{
  fs.mkdirSync(path.join(dir,'fresh-review'));fs.writeFileSync(path.join(dir,'fresh-review/runtime.private.json'),'{}');
  const error=Object.assign(Error('10 ABORTED: transaction aborted Bearer secret-token'),{code:10,details:'read aborted access_token=private-token'});
  const r=P.diagnostic(error,{stage:'fresh-seven-farm-read-only-review',directory:dir});
  assert.equal(r.code,10);assert.match(r.message,/transaction aborted/);assert.match(r.details,/read aborted/);assert.doesNotMatch(JSON.stringify(r),/secret-token|private-token/);
  assert.deepEqual(r.completedFiles,['runtime.private.json']);assert.equal(r.productionWrites,false);assert.equal(r.automaticRetry,false);
 }finally{fs.rmSync(dir,{recursive:true,force:true});}
});
test('history reconstructs appended row ordering with exact payload hashes; changing reason still fails',()=>{
 const H=require('../scripts/lib/seven-admission-history.cjs'),Release=require('../game-admin/functions/refinement-release.cjs'),f=fixture(),p=f.packet,all=p.binding.publication.payload.config;
 p.binding.selectedAssets=all.allowlist.slice(1).map(a=>({scopeHash:P.sha(JSON.stringify([a.uid,a.groupId,a.accountId]))}));
 const before=Release.validate({...all,allowlist:[all.allowlist[0],all.allowlist[3],all.allowlist[6]]});
 const c=Release.validate(all),record={...c,revision:6,reason:'白名單發布'},audit={action:'refinementPublishRelease',before:{config:before,version:'v5'}};
 const existing=new Set(before.allowlist.map(a=>a.uid)),added=c.allowlist.filter(a=>!existing.has(a.uid)).reverse();
 const payload={config:{...c,allowlist:[...before.allowlist,...added]},reason:record.reason,expectedRevision:5,
  confirmationHash:P.fingerprint({config:c,reason:record.reason,expectedRevision:5,previousVersion:'v5'}),confirm:true};
 const matched=H.matchFingerprint(record,audit,p,P.fingerprint({action:audit.action,payload}));assert.equal(matched,'PREVIOUS_ROWS_PLUS_NEW_FARMS_REORDERED');
 assert.equal(H.matchFingerprint(record,audit,p,P.fingerprint({action:audit.action,payload:{...payload,reason:'other'}})),null);
 assert.equal(H.matchFingerprint(record,audit,p,P.fingerprint({action:audit.action,payload:{...payload,expectedRevision:4}})),null);
});
