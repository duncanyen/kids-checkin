/** Bounded read-only history audit. Unexpected publications are reported, never approved or undone. */
const D=require('../../game-admin/functions/domain.cjs'),Release=require('../../game-admin/functions/refinement-release.cjs'),Form=require('./seven-admission-form.cjs');
const same=(a,b)=>a===undefined||b===undefined?a===b:D.fingerprint(a)===D.fingerprint(b),scope=a=>D.hash(JSON.stringify([a.uid,a.groupId,a.accountId]));
const config=r=>Release.validate({schemaVersion:r.schemaVersion,flags:r.flags,allowlist:r.allowlist});
const view=r=>({config:config(r),revision:r.revision,version:r.version,updatedAt:r.updatedAt});
function payloads(record,audit,p){
 const c=config(record),why=record.reason,revision=record.revision-1;
 if(audit.action==='refinementPauseRelease')return [undefined,false,true].map(pause=>({reason:why,expectedRevision:revision,confirm:true,...(pause===undefined?{}:{pauseStoneSources:pause})})).filter(payload=>{
  const before=audit.before?.config;if(!before)return false;const expected={...before,flags:{...before.flags,refinement:false,reset:false,...(payload.pauseStoneSources===true?{stoneSources:false}:{})}};
  return same(expected,c);
 });
 if(audit.action!=='refinementPublishRelease')return[];
 const ranked=Form.fields(p).rows,byScope=new Map(c.allowlist.map(a=>[scope(a),a]));
 const ordered=ranked.filter(a=>byScope.has(scope(a))).map(a=>byScope.get(scope(a)));
 const rest=c.allowlist.filter(a=>!ordered.some(b=>scope(b)===scope(a)));
 // After one form publication, the page reloads the normalized existing rows.
 // A later manual publication retains that prefix and appends new rows in entry order.
 const retained=(audit.before?.config?.allowlist||[]).filter(a=>byScope.has(scope(a))).map(a=>byScope.get(scope(a)));
 const retainedKeys=new Set(retained.map(scope));
 const continued=[...retained,...ordered.filter(a=>!retainedKeys.has(scope(a))),...rest.filter(a=>!retainedKeys.has(scope(a)))];
 const confirmationHash=D.fingerprint({config:c,reason:why,expectedRevision:revision,previousVersion:audit.before?.version});
 return[c,{...c,allowlist:[...ordered,...rest]},{...c,allowlist:continued}].map(config=>({config,reason:why,expectedRevision:revision,confirmationHash,confirm:true}));
}
function matchFingerprint(record,audit,p,fingerprint){
 if(!/^[a-f0-9]{64}$/.test(fingerprint||''))return null;
 const candidates=payloads(record,audit,p),index=candidates.findIndex(payload=>fingerprint===D.fingerprint({action:audit.action,payload}));
 if(index>=0)return audit.action==='refinementPublishRelease'?['NORMALIZED_ROWS','REVIEW_FORM_ROWS','PREVIOUS_ROWS_PLUS_NEW_FARMS'][index]:'PAUSE_PAYLOAD';
 if(audit.action!=='refinementPublishRelease')return null;
 const c=config(record);if(c.allowlist.length>8)return null;
 const byScope=new Map(c.allowlist.map(a=>[scope(a),a]));
 const prefix=(audit.before?.config?.allowlist||[]).filter(a=>byScope.has(scope(a))).map(a=>byScope.get(scope(a)));
 const keys=new Set(prefix.map(scope)),added=c.allowlist.filter(a=>!keys.has(scope(a)));
 if(!prefix.length||added.length>7)return null;
 const template=candidates[0];let checked=0;
 function search(remaining,chosen){
  if(!remaining.length){if(++checked>5040)return false;const payload={...template,config:{...c,allowlist:[...prefix,...chosen]}};
   return fingerprint===D.fingerprint({action:audit.action,payload});}
  for(let i=0;i<remaining.length;i++)if(search([...remaining.slice(0,i),...remaining.slice(i+1)],[...chosen,remaining[i]]))return true;
  return false;
 }
 return search(added,[])?'PREVIOUS_ROWS_PLUS_NEW_FARMS_REORDERED':null;
}
async function audit(db,p,evidence){return db.runTransaction(async t=>{
 const snap=await t.get(db.doc('ops_refinement_release/current')),current=snap.data(),base=p.binding.currentRelease.revision,approved=p.binding.publication.payload,operator=p.operatorUid;
 const issues=[],rows=[];
 if(!Number.isSafeInteger(current?.revision)||current.revision<base||current.revision>base+10)throw Error('BOUNDED_RELEASE_HISTORY_REQUIRED');
 const q=await t.get(db.collection('ops_refinement_release_versions').where('revision','>=',base).where('revision','<=',current.revision).orderBy('revision').limit(12));
 const docs=q.docs.map(s=>({id:s.id,record:s.data()}));
 if(docs.length!==current.revision-base+1||new Set(docs.map(s=>s.record.revision)).size!==docs.length)issues.push('HISTORY_GAP_DUPLICATE_OR_QUERY_LIMIT');
 let previous=null;
 for(const {id,record:r}of docs){
  const problems=[];let c;try{c=config(r);}catch{problems.push('INVALID_CONFIG');}
  if(id!==r.version||!c||r.contentHash!==D.fingerprint(c))problems.push('IMMUTABLE_CONTENT_NOT_VERIFIED');
  if(r.revision===base){if(!c||!same(view(r),p.binding.currentRelease))problems.push('APPROVED_BASELINE_CHANGED');}
  let a=null,receipt=null,receiptId=null,matchedOrdering=null;
  if(r.revision>base){
   a=(await t.get(db.doc('ops_audit/'+D.id(r.version)))).data();
   const idValid=!!a&&/^[A-Za-z0-9_-]{8,80}$/.test(a.requestId||'')&&typeof a.adminUid==='string'&&a.adminUid.length<=160&&!a.adminUid.includes('/');
   if(idValid){receiptId=D.hash(a.adminUid+':'+a.requestId);receipt=(await t.get(db.doc('ops_refinement_release_requests/'+receiptId))).data();}
   if(!previous||previous.revision!==r.revision-1||!c||!same(r.before,config(previous))||!a||!same(a.before,view(previous)))problems.push('HISTORY_CHAIN_NOT_VERIFIED');
   if(!idValid||r.version!=='release-'+receiptId||a.adminUid!==r.publishedBy||r.publishedBy!==operator)problems.push('PUBLICATION_IDENTITY_NOT_VERIFIED');
   if(!a||!['refinementPublishRelease','refinementPauseRelease'].includes(a.action)||a.result!=='success'||!same(a.after,Object.fromEntries(Object.entries(r).filter(([k])=>k!=='before')))||a.createdAt!==r.updatedAt)problems.push('AUDIT_NOT_VERIFIED');
   matchedOrdering=receipt&&c&&a?matchFingerprint(r,a,p,receipt.fingerprint):null;
   if(!matchedOrdering)problems.push('RAW_REQUEST_FINGERPRINT_NOT_VERIFIED');
   if(!receipt||receipt.response?.version!==r.version||receipt.response?.revision!==r.revision||receipt.response?.serverGateEnabled!==true||!c||!same(receipt.response?.flags,c.flags)||receipt.createdAt!==r.updatedAt)problems.push('REQUEST_RESPONSE_NOT_VERIFIED');
  }
  const matches=!!c&&same(c,approved.config);
  rows.push({revision:r.revision,baseline:r.revision===base,version:r.version,publishedAtUtc:Number.isFinite(r.updatedAt)?new Date(r.updatedAt).toISOString():null,
   reason:r.reason??null,action:a?.action??null,requestId:a?.requestId??null,rawRequestMatchedOrdering:matchedOrdering,publisherMatchesApprovedOperator:r.publishedBy===operator,
   flags:c?.flags??null,allowlistCount:c?.allowlist.length??null,admissionMatchesApproved:matches,reasonMatchesApproved:r.reason===approved.reason,
   scopes:c?.allowlist.map(({groupId,accountId})=>({groupId,accountId}))??[],requestReceiptChecked:r.revision>base,requestReceiptFound:!!receipt,
   integrityVerified:problems.length===0,issues:problems});
  issues.push(...problems.map(s=>'REVISION_'+r.revision+':'+s));previous=r;
 }
 const last=docs.find(s=>s.record.version===current.version)?.record;
 if(!last||!same(Object.fromEntries(Object.entries(last).filter(([k])=>k!=='before')),current))issues.push('CURRENT_AND_IMMUTABLE_VERSION_DIFFER');
 let active=null;try{active=config(current);if(current.contentHash!==D.fingerprint(active))issues.push('CURRENT_CONTENT_HASH_INVALID');}catch{issues.push('CURRENT_CONFIG_INVALID');}
 for(const[name,module]of [['refining','refinement-config.cjs'],['stones','refinement-stone-rewards.cjs'],['reset','refinement-reset-config.cjs']]){
  const v=await require('../../game-admin/functions/'+module).active(db,t,Date.now());if(!same(v,evidence.config[name]))issues.push('CONFIG_CHANGED:'+name);
 }
 if(!same((await t.get(db.doc('ops_game_config/combat'))).data(),evidence.combat))issues.push('COMBAT_CONFIG_CHANGED');
 for(const r of p.binding.receipts){const live=(await t.get(db.doc('ops_weapon_migration_batch_runs/'+r.batchPlanHash))).data();if(D.fingerprint(live??null)!==r.receiptHash)issues.push('MIGRATION_RECEIPT_CHANGED');}
 const unexpected=current.revision!==base+1;
 return{revision:current.revision,version:current.version,flags:active?.flags??null,allowlistCount:active?.allowlist.length??null,
  expectedRevision:base+1,additionalPublicationCount:Math.max(0,current.revision-base-1),unexpectedRevision:unexpected,
  currentAdmissionMatchesApproved:!!active&&same(active,approved.config),currentReasonMatchesApproved:current.reason===approved.reason,
  historyIntegrityVerified:issues.length===0,issues,history:rows,
  requestReceiptFound:rows.find(r=>r.version===current.version)?.requestReceiptFound??false,
  requestId:rows.find(r=>r.version===current.version)?.requestId??null,
  singlePublicationApprovalSatisfied:!unexpected&&issues.length===0&&!!active&&same(active,approved.config)&&current.reason===approved.reason};
 },{readOnly:true});}
module.exports={payloads,matchFingerprint,audit};
