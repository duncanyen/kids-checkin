#!/usr/bin/env node
/** Cloud Shell prepares a fresh packet or reads postcheck. Only authenticated browser calls publish. */
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const APPROVED='46db63b7dc2108753d48921369123c3c6ddc56f38e9dccaf564903e90a2213e1';
const REVIEW_SOURCE='cd39daf7b278ed29feb9e9722d9669eb89d5491c260187b2dfe82b3e32e31300';
const OPERATOR='ZyfeaiSdpwQn3bHZkcZHtaXfJsm2';
const THIRD=path.join(process.env.HOME||'', 'nexus-selected-third-entry.fqRhCo/result/final-prepared-37138625c51d4cd2b555a40db1425643');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
const fingerprint=v=>sha(JSON.stringify(canonical(v))),same=(a,b)=>fingerprint(a)===fingerprint(b);
let progress={stage:'arguments',directory:null};
function diagnostic(error,state=progress){
 const redact=value=>String(value??'').replace(/Bearer\s+[^\s"']+/gi,'Bearer [REDACTED]')
  .replace(/((?:access_token|refresh_token|id_token)["']?\s*[:=]\s*["']?)[^\s,"'&]+/gi,'$1[REDACTED]');
 let completedFiles=[];try{completedFiles=fs.readdirSync(path.join(state.directory,'fresh-review')).filter(n=>n.endsWith('.json'));}catch{}
 let freshReviewStatus=null,farmIssues=[];
 try{const summary=json(path.join(state.directory,'fresh-review/summary.json'));freshReviewStatus=summary.status??null;farmIssues=summary.issues??[];}catch{}
 return{stage:state.stage,code:error?.code??null,name:error?.name||'Error',message:redact(error?.message).slice(0,3000),details:redact(error?.details).slice(0,3000),
  sourceFrames:String(error?.stack||'').split('\n').filter(s=>s.includes('/scripts/')||s.includes('/game-admin/')).slice(0,8).map(redact),
  completedFiles,freshReviewStatus,farmIssues,productionWrites:false,publicationExecuted:false,automaticRetry:false};
}
function read(p){const s=fs.lstatSync(p);if(!s.isFile()||s.isSymbolicLink()||s.size>4194304)throw Error('BOUNDED_REGULAR_FILE_REQUIRED');return fs.readFileSync(p);}
const json=p=>JSON.parse(read(p));
function save(dir,name,value){fs.writeFileSync(path.join(dir,name),JSON.stringify(value,null,2)+'\n',{flag:'wx',mode:0o600});}
function output(dir){dir=path.resolve(dir);for(let p=dir;;p=path.dirname(p)){if(fs.existsSync(path.join(p,'.git')))throw Error('PRIVATE_OUTPUT_OUTSIDE_GIT_REQUIRED');if(path.dirname(p)===p)break;}
 if(fs.existsSync(dir))throw Error('NEW_OUTPUT_REQUIRED');fs.mkdirSync(dir,{recursive:true,mode:0o700});return dir;}
function verify(root,files){for(const[n,h]of Object.entries(files)){
 if(!/^(scripts|game-admin)\//.test(n)||n.split('/').some(x=>!x||x==='.'||x==='..')||sha(read(path.join(root,n)))!==h)throw Error('SOURCE_CHANGED');}}
function original(review){
 const raw=json(path.join(review,'admission-proposal.private.json'));
 if(raw.reviewHash!==APPROVED||fingerprint(raw.binding)!==APPROVED||raw.binding.sourceManifestHash!==REVIEW_SOURCE)throw Error('EXACT_APPROVED_REVIEW_REQUIRED');
 const root=path.join(path.dirname(review),'source'),files=json(path.join(root,'scripts/seven-farm-admission-sources.json')).files;
 if(Object.keys(files).length!==12||fingerprint(files)!==REVIEW_SOURCE)throw Error('EXACT_REVIEW_SOURCE_REQUIRED');verify(root,files);
 const evidence=json(path.join(review,'controls-before.private.json'));
 if(fingerprint(evidence)!==raw.binding.configEvidenceHash)throw Error('REVIEW_CONFIG_EVIDENCE_CHANGED');
 const E=require(path.join(root,'scripts/review-seven-farm-admission.cjs'));
 return{raw,evidence,E,root,files};
}
function semantic(binding){const copy=structuredClone(binding);delete copy.checkedAt;for(const row of copy.selectedAssets)delete row.readTime;return copy;}
function unchanged(approved,fresh){if(!same(semantic(approved),semantic(fresh)))throw Error('ASSETS_CONFIG_RUNTIME_REVISION_OR_PERMISSIONS_CHANGED_NO_PUBLICATION');}
function packet(raw,evidence,now=Date.now()){
 const requestId='seven-'+APPROVED,version='release-'+sha(OPERATOR+':'+requestId);
 return{schema:1,reviewHash:APPROVED,binding:raw.binding,operatorUid:OPERATOR,requestId,version,preflightAt:now,expiresAt:now+300000,configEvidence:evidence};
}
function browserScript(publish,p){return `/* 已核准七農場；只在已登入營運中心執行。不輸出 Token。 */\n(async()=>{\nconst packet=${JSON.stringify(p)};\nconst runtime=await import('/runtime.js?v=20261116-taiwan');\nconst publish=${publish.toString()};\ntry{await publish(packet,{origin:location.origin,crypto,storage:localStorage,now:Date.now,api:runtime.api,\nidentity:async()=>{const user=await new Promise((resolve,reject)=>{let off;off=runtime.observe(u=>{queueMicrotask(()=>off?.());u?resolve(u):reject(Error('請先登入營運中心'));});});return runtime.identity(user);},\nreport:r=>console.log(JSON.stringify(r,null,2))});}catch(e){console.error('七農場發布停止；如曾送出只做Cloud Shell唯讀postcheck：',e.code||e.message);}\n})();\n`;}
async function liveSession(original){
 const op=json(path.join(THIRD,'operation.private.json'));if(op.planHash!==original.E.THIRD.plan||op.batchPlanHash!==original.E.THIRD.batch||fingerprint(op.sourceSha256)!==original.E.THIRD.source)throw Error('THIRD_SOURCE_REQUIRED');verify(path.join(THIRD,'source'),op.sourceSha256);
 const T=require(path.join(THIRD,'source/scripts/run-selected-third-entry.cjs')),loaded=T.load(THIRD),c=loaded.completed;
 return{loaded,c,session:await c.Second.connect(c.loaded.old)};
}
async function auditPublished(db,p,oldEvidence,E,receiptPayload=p.binding.publication.payload){return db.runTransaction(async t=>{
 const after=await require(path.join(__dirname,'..','game-admin/functions/refinement-release.cjs')).createReleaseControl({db}).current(t);
 const raw=(await t.get(db.doc('ops_refinement_release/current'))).data(),immutable=(await t.get(db.doc('ops_refinement_release_versions/'+p.version))).data(),receiptId=sha(OPERATOR+':'+p.requestId),
  receipt=(await t.get(db.doc('ops_refinement_release_requests/'+receiptId))).data(),audit=(await t.get(db.doc('ops_audit/'+p.version))).data(),payload=p.binding.publication.payload;
 const issues=[];
 if(after.revision!==5||after.version!==p.version||!same(after.config,payload.config)||raw?.contentHash!==fingerprint(payload.config)||raw?.publishedBy!==OPERATOR||raw?.reason!==payload.reason)issues.push('EXACT_RELEASE_NOT_VERIFIED');
 if(!immutable||!same(immutable,{...raw,before:p.binding.currentRelease.config}))issues.push('IMMUTABLE_RELEASE_NOT_VERIFIED');
 if(receipt?.fingerprint!==fingerprint({action:'refinementPublishRelease',payload:receiptPayload})||receipt?.response?.version!==p.version||receipt.response.revision!==5||receipt.response.serverGateEnabled!==true||!same(receipt.response.flags,payload.config.flags)||receipt.createdAt!==raw?.updatedAt)issues.push('REQUEST_RECEIPT_NOT_VERIFIED');
 if(audit?.action!=='refinementPublishRelease'||audit.adminUid!==OPERATOR||audit.requestId!==p.requestId||audit.result!=='success'||!same(audit.after,raw)||!same(audit.before,p.binding.currentRelease)||audit.createdAt!==raw?.updatedAt)issues.push('AUDIT_NOT_VERIFIED');
 for(const[name,module]of [['refining','refinement-config.cjs'],['stones','refinement-stone-rewards.cjs'],['reset','refinement-reset-config.cjs']]){
  const v=await require(path.join(__dirname,'..','game-admin/functions',module)).active(db,t,Date.now());if(!same(v,oldEvidence.config[name]))issues.push('CONFIG_CHANGED:'+name);
 }
 const combat=(await t.get(db.doc('ops_game_config/combat'))).data();if(!same(combat,oldEvidence.combat))issues.push('COMBAT_CONFIG_CHANGED');
 for(const r of p.binding.receipts){const live=(await t.get(db.doc('ops_weapon_migration_batch_runs/'+r.batchPlanHash))).data();if(fingerprint(live??null)!==r.receiptHash)issues.push('MIGRATION_RECEIPT_CHANGED');}
 return{issues,revision:after.revision,version:after.version,allowlistCount:after.config.allowlist.length,flags:after.config.flags,requestReceiptFound:!!receipt};
 });}
async function auditFormPublished(db,p,oldEvidence,E){
 // The existing UI generates a UUID requestId. Discover it from the exact current
 // version's audit, then verify identity, payload, version, receipt and prior state.
 const found=await db.runTransaction(async t=>{
  const current=(await t.get(db.doc('ops_refinement_release/current'))).data();
  if(current?.revision!==5||!/^release-[a-f0-9]{64}$/.test(current?.version||''))return{current};
  const audit=(await t.get(db.doc('ops_audit/'+current.version))).data();
  if(!/^[A-Za-z0-9_-]{8,80}$/.test(audit?.requestId||'')||audit?.adminUid!==OPERATOR||current.publishedBy!==OPERATOR||
   current.version!=='release-'+sha(OPERATOR+':'+audit.requestId))return{current,audit};
  const receipt=(await t.get(db.doc('ops_refinement_release_requests/'+sha(OPERATOR+':'+audit.requestId)))).data();return{current,audit,receipt};
 },{readOnly:true});
 const {current,audit,receipt}=found;
 if(!receipt||!audit)return{issues:['EXACT_FORM_PUBLICATION_NOT_FOUND_POSTCHECK_ONLY'],revision:current?.revision??0,version:current?.version??null,allowlistCount:current?.allowlist?.length??0,requestReceiptFound:!!receipt};
 const form=require('./lib/seven-admission-form.cjs').fields(p),formHash=fingerprint({action:'refinementPublishRelease',payload:form.payload});
 const actual={...p,requestId:audit.requestId,version:current.version};
 const result=await auditPublished(db,actual,oldEvidence,E,receipt.fingerprint===formHash?form.payload:p.binding.publication.payload);
 return{...result,requestId:actual.requestId,publicationRoute:receipt.fingerprint===formHash?'OPERATIONS_CENTER_FORM':'BOUND_PREPARED_PAYLOAD'};
}
async function main(args=process.argv.slice(2)){
 progress={stage:'arguments',directory:null};
 process.umask(0o077);
 if(args.length!==5||!['prepare','postcheck','form','form-postcheck','history-postcheck'].includes(args[0])||args[1]!=='--review-dir'||args[3]!=='--output')throw Error('PREPARE_FORM_OR_READ_ONLY_POSTCHECK_ONLY');
 if(process.env.FIRESTORE_EMULATOR_HOST||process.env.FIREBASE_AUTH_EMULATOR_HOST)throw Error('PRODUCTION_METADATA_REQUIRED');
 progress.stage='verify-approved-local-review';
 const mode=args[0],review=fs.realpathSync(args[2]),o=original(review),dir=output(args[4]);progress.directory=dir;
 if(mode==='prepare'||mode==='form'){
  console.log('重新唯讀核對七農場與現行設定；變更即停止，不發布');
  const log=console.log,lines=[];
  progress.stage='fresh-seven-farm-read-only-review';
  try{console.log=(...a)=>lines.push(a.join(' '));await o.E.main(['--completed-third-dir',THIRD,'--output',path.join(dir,'fresh-review')]);}
  finally{console.log=log;save(dir,'fresh-review-log.private.json',{lines});}
  progress.stage='compare-approved-evidence';
  const fresh=json(path.join(dir,'fresh-review/admission-proposal.private.json'));unchanged(o.raw.binding,fresh.binding);
  const p=packet(o.raw,o.evidence);
  progress.stage='read-existing-publication-evidence';
  const {session}=await liveSession(o);try{
   const existing=await session.db.getAll(...['ops_refinement_release_requests/'+sha(OPERATOR+':'+p.requestId),'ops_refinement_release_versions/'+p.version,'ops_audit/'+p.version].map(n=>session.db.doc(n)));
   if(existing.some(s=>s.exists))throw Error('EXISTING_PUBLICATION_EVIDENCE_POSTCHECK_ONLY');
  }finally{await session.close();}
  if(mode==='form'){
   progress.stage='write-local-form-fields';
   const Form=require('./lib/seven-admission-form.cjs'),data=Form.fields(p),instructions=Form.text(p,data),checkedAt=new Date().toISOString();
   save(dir,'form-fields.private.json',{reviewHash:APPROVED,checkedAt,...data});
   fs.writeFileSync(path.join(dir,'form-fields.private.txt'),instructions,{flag:'wx',mode:0o600});
   const result={status:'SEVEN_ADMISSION_FORM_READY_NOT_PUBLISHED',reviewHash:APPROVED,checkedAt,expectedRevision:4,nextRevision:5,preservedFarms:1,newFarms:7,
    allowlistCount:8,confirmationHash:data.confirmationHash,formFields:path.join(dir,'form-fields.private.txt'),productionWrites:false,publicationExecuted:false,
    requiresConsole:false,automaticRetry:false,automaticPause:false,automaticRollback:false};
   save(dir,'summary.json',result);console.log(JSON.stringify(result,null,2));console.log(instructions);return;
  }
  const publish=require('./lib/seven-admission-browser.cjs');
  // No credentials, cookie or tokens enter this packet. Runtime supplies its own login.
  save(dir,'publication-packet.private.json',p);fs.writeFileSync(path.join(dir,'publish.browser.js'),browserScript(publish,p),{flag:'wx',mode:0o600});
  const result={status:'APPROVED_SEVEN_PUBLICATION_READY_FOR_AUTHENTICATED_BROWSER',reviewHash:APPROVED,requestId:p.requestId,expectedRevision:4,nextRevision:5,
   preservedFarms:1,newFarms:7,allowlistCount:8,expiresAt:new Date(p.expiresAt).toISOString(),
   browserScript:path.join(dir,'publish.browser.js'),productionWrites:false,publicationExecuted:false,credentialsExported:false,
   automaticRetry:false,automaticPause:false,automaticRollback:false};save(dir,'summary.json',result);console.log(JSON.stringify(result,null,2));return;
 }
 progress.stage='read-postcheck-runtime';
 const p=packet(o.raw,o.evidence),{c,session}=await liveSession(o);
 try{
  const db=o.E.readOnly(session.db),live=await c.Second.metadata(session,c.loaded.old),operator=await o.E.operator(session.token);
  progress.stage='read-publication-postcheck';
  const result=mode==='history-postcheck'?await require('./lib/seven-admission-history.cjs').audit(db,p,o.evidence):mode==='form-postcheck'?await auditFormPublished(db,p,o.evidence,o.E):await auditPublished(db,p,o.evidence,o.E);if(live.runtimeHash!==p.binding.runtimeHash)result.issues.push('RUNTIME_CHANGED');if(!same(operator,p.binding.operator))result.issues.push('OPERATOR_CHANGED');
  if(mode==='history-postcheck'&&result.issues.length)result.singlePublicationApprovalSatisfied=false;
  save(dir,'runtime.private.json',live);save(dir,'postcheck.private.json',result);
  const summary={status:mode==='history-postcheck'?'SEVEN_ADMISSION_HISTORY_REVIEW_ONLY':result.issues.length?'SEVEN_ADMISSION_POSTCHECK_REQUIRED_NO_RESUBMIT':'SEVEN_ADMISSION_PUBLICATION_VERIFIED',
   reviewHash:APPROVED,requestId:mode==='form-postcheck'?(result.requestId??null):p.requestId,...result,statisticsAllEightClosed:live.statistics.length===8,
   productionWrites:false,migrationExecuted:false,publicationExecuted:false,automaticRetry:false,automaticPause:false,automaticRollback:false,output:dir};
  save(dir,'summary.json',summary);console.log(JSON.stringify(summary,null,2));
 }finally{await session.close();}
}
if(require.main===module)main().catch(e=>{const result=diagnostic(e);try{if(progress.directory)save(progress.directory,'failure.private.json',result);}catch{}
 console.error('READ_ONLY_DIAGNOSTIC_JSON:'+JSON.stringify(result));process.exitCode=2;});
module.exports={APPROVED,REVIEW_SOURCE,OPERATOR,sha,fingerprint,same,semantic,unchanged,packet,browserScript,auditPublished,auditFormPublished,diagnostic,main};
